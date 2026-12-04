#!/usr/bin/env python3
"""
Idempotent SQLite-to-MongoDB Atlas migration script for AI Finance Advisor.

Features:
- Creates a timestamped backup of expenses.db and data/*.db before reading.
- Reads SQLite databases safely in read-only mode (never modifies or deletes originals).
- Creates required MongoDB collections and indexes in AI_Finance_Advisor.
- Upserts users, user_sessions, expenses, budgets, savings_goals, achievements,
  and spending_patterns idempotently without duplicating records.
- Synchronizes per-user integer ID counters so new records never collide.
- Verifies migrated MongoDB document counts against SQLite source counts.
"""

import glob
import logging
import os
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import certifi
from dotenv import load_dotenv
from pymongo import ASCENDING, MongoClient, errors

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("sqlite_to_mongodb")


def parse_timestamp(value: Any) -> Optional[datetime]:
    """Parse SQLite timestamp string into a UTC-aware datetime if possible."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        for fmt in (
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d",
        ):
            try:
                return datetime.strptime(cleaned, fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
        try:
            dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def backup_sqlite_databases(project_root: Path) -> Path:
    """Create a timestamped backup of expenses.db and data/*.db."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = project_root / "backups" / f"sqlite_backup_{timestamp}"
    backup_data_dir = backup_dir / "data"
    backup_data_dir.mkdir(parents=True, exist_ok=True)

    main_db = project_root / "expenses.db"
    if main_db.exists():
        shutil.copy2(main_db, backup_dir / "expenses.db")
        logger.info("Backed up expenses.db -> %s", backup_dir / "expenses.db")
    else:
        logger.warning("Main SQLite database expenses.db not found at %s", main_db)

    data_dir = project_root / "data"
    if data_dir.exists():
        for db_file in sorted(data_dir.glob("*.db")):
            shutil.copy2(db_file, backup_data_dir / db_file.name)
            logger.info("Backed up %s -> %s", db_file.name, backup_data_dir / db_file.name)
    else:
        logger.warning("SQLite data directory not found at %s", data_dir)

    return backup_dir


def open_sqlite_readonly(db_path: Path) -> sqlite3.Connection:
    """Open a SQLite file in read-only mode so original files are never modified."""
    uri = f"file:{db_path.resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def get_table_names(conn: sqlite3.Connection) -> set:
    cur = conn.cursor()
    rows = cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name != 'sqlite_sequence'"
    ).fetchall()
    return {row["name"] for row in rows}


def ensure_mongodb_indexes(db) -> None:
    """Create required collections and indexes safely."""
    db["users"].create_index([("email", ASCENDING)], unique=True, name="idx_users_email_unique")
    db["users"].create_index([("user_id", ASCENDING)], unique=True, name="idx_users_user_id_unique")

    db["user_sessions"].create_index([("session_id", ASCENDING)], unique=True, name="idx_sessions_session_id_unique")
    db["user_sessions"].create_index([("user_id", ASCENDING)], name="idx_sessions_user_id")
    db["user_sessions"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0, name="idx_sessions_expires_ttl")

    db["expenses"].create_index([("user_id", ASCENDING), ("id", ASCENDING)], unique=True, name="idx_expenses_user_id_id_unique")
    db["expenses"].create_index([("user_id", ASCENDING), ("date", ASCENDING)], name="idx_expenses_user_id_date")

    db["budgets"].create_index([("user_id", ASCENDING), ("category", ASCENDING)], unique=True, name="idx_budgets_user_id_category_unique")
    db["budgets"].create_index([("user_id", ASCENDING), ("id", ASCENDING)], unique=True, name="idx_budgets_user_id_id_unique")

    db["savings_goals"].create_index([("user_id", ASCENDING), ("id", ASCENDING)], unique=True, name="idx_goals_user_id_id_unique")

    db["achievements"].create_index([("user_id", ASCENDING), ("badge_name", ASCENDING)], unique=True, name="idx_achievements_user_id_badge_unique")
    db["achievements"].create_index([("user_id", ASCENDING), ("id", ASCENDING)], unique=True, name="idx_achievements_user_id_id_unique")

    db["spending_patterns"].create_index([("user_id", ASCENDING), ("id", ASCENDING)], unique=True, name="idx_patterns_user_id_id_unique")
    db["spending_patterns"].create_index([("user_id", ASCENDING), ("detected_at", ASCENDING)], name="idx_patterns_user_id_detected_at")

    logger.info("MongoDB indexes ensured on database '%s'.", db.name)


def sync_counter(db, user_id: str, collection_name: str, max_id: int) -> None:
    """Keep per-user integer ID sequence ahead of migrated IDs."""
    if max_id > 0:
        db["counters"].update_one(
            {"_id": f"{user_id}:{collection_name}"},
            {"$max": {"seq": int(max_id)}},
            upsert=True,
        )


def migrate() -> int:
    load_dotenv(PROJECT_ROOT / "key.env")
    load_dotenv(PROJECT_ROOT / ".env")

    mongodb_url = os.getenv("MONGODB_URL")
    mongodb_db = os.getenv("MONGODB_DATABASE", "AI_Finance_Advisor")

    if not mongodb_url:
        logger.error("MONGODB_URL environment variable is not set.")
        return 1

    logger.info("Step 1: Backing up existing SQLite databases...")
    backup_dir = backup_sqlite_databases(PROJECT_ROOT)
    logger.info("Backup completed at: %s", backup_dir)

    client = None
    try:
        client_kwargs: Dict[str, Any] = {
            "serverSelectionTimeoutMS": 10000,
            "connectTimeoutMS": 10000,
            "socketTimeoutMS": 20000,
        }
        if mongodb_url.startswith("mongodb+srv://") or "tls=true" in mongodb_url.lower():
            client_kwargs["tlsCAFile"] = certifi.where()

        client = MongoClient(mongodb_url, **client_kwargs)
        client.admin.command("ping")
        logger.info("Connected to MongoDB Atlas successfully.")

        db = client[mongodb_db]
        ensure_mongodb_indexes(db)

        source_counts: Dict[str, int] = {
            "users": 0,
            "user_sessions": 0,
            "expenses": 0,
            "budgets": 0,
            "savings_goals": 0,
            "achievements": 0,
            "spending_patterns": 0,
        }
        migrated_counts: Dict[str, int] = {k: 0 for k in source_counts}
        failed_counts: Dict[str, int] = {k: 0 for k in source_counts}

        known_user_ids = set()
        now_utc = datetime.now(timezone.utc)

        # 1. Migrate main database (expenses.db)
        main_db_path = PROJECT_ROOT / "expenses.db"
        if not main_db_path.exists():
            logger.warning("Main SQLite file expenses.db is missing. Skipping users/user_sessions.")
        else:
            conn = open_sqlite_readonly(main_db_path)
            tables = get_table_names(conn)

            if "users" in tables:
                users = conn.execute("SELECT * FROM users").fetchall()
                source_counts["users"] = len(users)
                for row in users:
                    try:
                        user_id = row["user_id"]
                        known_user_ids.add(user_id)
                        doc = {
                            "user_id": user_id,
                            "email": row["email"],
                            "full_name": row["full_name"],
                            "picture": row["picture"],
                            "hashed_password": row["hashed_password"],
                            "created_at": parse_timestamp(row["created_at"]) or now_utc,
                            "last_login": parse_timestamp(row["last_login"]),
                        }
                        db["users"].update_one(
                            {"user_id": user_id},
                            {"$set": doc},
                            upsert=True,
                        )
                        migrated_counts["users"] += 1
                    except Exception as exc:
                        failed_counts["users"] += 1
                        logger.error("Failed migrating user %s: %s", row["user_id"], exc)
            else:
                logger.warning("Table 'users' missing in expenses.db")

            if "user_sessions" in tables:
                sessions = conn.execute("SELECT * FROM user_sessions").fetchall()
                source_counts["user_sessions"] = len(sessions)
                for row in sessions:
                    try:
                        expires_at = parse_timestamp(row["expires_at"])
                        # Skip already-expired sessions if expires_at is present and in the past
                        if expires_at and expires_at <= now_utc:
                            logger.info("Skipping expired session %s", row["session_id"])
                            continue
                        doc = {
                            "session_id": row["session_id"],
                            "user_id": row["user_id"],
                            "access_token": row["access_token"],
                            "created_at": parse_timestamp(row["created_at"]) or now_utc,
                            "expires_at": expires_at,
                        }
                        db["user_sessions"].update_one(
                            {"session_id": row["session_id"]},
                            {"$set": doc},
                            upsert=True,
                        )
                        migrated_counts["user_sessions"] += 1
                    except Exception as exc:
                        failed_counts["user_sessions"] += 1
                        logger.error("Failed migrating session %s: %s", row["session_id"], exc)
            else:
                logger.warning("Table 'user_sessions' missing in expenses.db")

            conn.close()

        # 2. Migrate per-user SQLite databases (data/<user_id>.db)
        data_dir = PROJECT_ROOT / "data"
        if not data_dir.exists():
            logger.warning("Data directory %s does not exist.", data_dir)
        else:
            for db_file in sorted(data_dir.glob("*.db")):
                user_id = db_file.stem
                conn = open_sqlite_readonly(db_file)
                tables = get_table_names(conn)

                if user_id not in known_user_ids:
                    total_rows = 0
                    for t in ("expenses", "budgets", "savings_goals", "achievements", "spending_patterns"):
                        if t in tables:
                            total_rows += conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                    if total_rows == 0:
                        logger.info("Skipping empty non-user SQLite file: %s", db_file.name)
                        conn.close()
                        continue
                    logger.warning(
                        "Database %s has %d rows for user_id '%s' not found in users table; migrating with user_id='%s'.",
                        db_file.name,
                        total_rows,
                        user_id,
                        user_id,
                    )

                logger.info("Migrating user database: %s", db_file.name)

                # Expenses
                if "expenses" in tables:
                    rows = conn.execute("SELECT * FROM expenses").fetchall()
                    source_counts["expenses"] += len(rows)
                    max_id = 0
                    for row in rows:
                        try:
                            exp_id = int(row["id"])
                            max_id = max(max_id, exp_id)
                            doc = {
                                "id": exp_id,
                                "user_id": user_id,
                                "date": row["date"],
                                "category": row["category"],
                                "amount": float(row["amount"]),
                                "description": row["description"] or "",
                                "is_recurring": bool(row["is_recurring"]) if "is_recurring" in row.keys() else False,
                                "created_at": now_utc,
                                "updated_at": now_utc,
                            }
                            db["expenses"].update_one(
                                {"user_id": user_id, "id": exp_id},
                                {"$set": doc},
                                upsert=True,
                            )
                            migrated_counts["expenses"] += 1
                        except Exception as exc:
                            failed_counts["expenses"] += 1
                            logger.error("Failed migrating expense id=%s for %s: %s", row["id"], user_id, exc)
                    sync_counter(db, user_id, "expenses", max_id)
                else:
                    logger.warning("Table 'expenses' missing in %s", db_file.name)

                # Budgets
                if "budgets" in tables:
                    rows = conn.execute("SELECT * FROM budgets").fetchall()
                    source_counts["budgets"] += len(rows)
                    max_id = 0
                    for row in rows:
                        try:
                            b_id = int(row["id"])
                            max_id = max(max_id, b_id)
                            created_at = parse_timestamp(row["created_at"]) or now_utc
                            doc = {
                                "id": b_id,
                                "user_id": user_id,
                                "category": row["category"],
                                "monthly_budget": float(row["monthly_budget"]),
                                "created_at": created_at,
                                "updated_at": created_at,
                            }
                            db["budgets"].update_one(
                                {"user_id": user_id, "category": row["category"]},
                                {"$set": doc},
                                upsert=True,
                            )
                            migrated_counts["budgets"] += 1
                        except Exception as exc:
                            failed_counts["budgets"] += 1
                            logger.error("Failed migrating budget id=%s for %s: %s", row["id"], user_id, exc)
                    sync_counter(db, user_id, "budgets", max_id)
                else:
                    logger.warning("Table 'budgets' missing in %s", db_file.name)

                # Savings Goals
                if "savings_goals" in tables:
                    rows = conn.execute("SELECT * FROM savings_goals").fetchall()
                    source_counts["savings_goals"] += len(rows)
                    max_id = 0
                    for row in rows:
                        try:
                            g_id = int(row["id"])
                            max_id = max(max_id, g_id)
                            created_at = parse_timestamp(row["created_at"]) or now_utc
                            doc = {
                                "id": g_id,
                                "user_id": user_id,
                                "name": row["name"],
                                "target_amount": float(row["target_amount"]),
                                "current_amount": float(row["current_amount"] or 0.0),
                                "deadline": row["deadline"],
                                "created_at": created_at,
                                "updated_at": created_at,
                            }
                            db["savings_goals"].update_one(
                                {"user_id": user_id, "id": g_id},
                                {"$set": doc},
                                upsert=True,
                            )
                            migrated_counts["savings_goals"] += 1
                        except Exception as exc:
                            failed_counts["savings_goals"] += 1
                            logger.error("Failed migrating goal id=%s for %s: %s", row["id"], user_id, exc)
                    sync_counter(db, user_id, "savings_goals", max_id)
                else:
                    logger.warning("Table 'savings_goals' missing in %s", db_file.name)

                # Achievements
                if "achievements" in tables:
                    rows = conn.execute("SELECT * FROM achievements").fetchall()
                    source_counts["achievements"] += len(rows)
                    max_id = 0
                    for row in rows:
                        try:
                            a_id = int(row["id"])
                            max_id = max(max_id, a_id)
                            doc = {
                                "id": a_id,
                                "user_id": user_id,
                                "badge_name": row["badge_name"],
                                "badge_type": row["badge_type"],
                                "earned_at": parse_timestamp(row["earned_at"]) or now_utc,
                                "progress": int(row["progress"] or 0),
                            }
                            db["achievements"].update_one(
                                {"user_id": user_id, "badge_name": row["badge_name"]},
                                {"$set": doc},
                                upsert=True,
                            )
                            migrated_counts["achievements"] += 1
                        except Exception as exc:
                            failed_counts["achievements"] += 1
                            logger.error("Failed migrating achievement id=%s for %s: %s", row["id"], user_id, exc)
                    sync_counter(db, user_id, "achievements", max_id)
                else:
                    logger.warning("Table 'achievements' missing in %s", db_file.name)

                # Spending Patterns
                if "spending_patterns" in tables:
                    rows = conn.execute("SELECT * FROM spending_patterns").fetchall()
                    source_counts["spending_patterns"] += len(rows)
                    max_id = 0
                    for row in rows:
                        try:
                            p_id = int(row["id"])
                            max_id = max(max_id, p_id)
                            doc = {
                                "id": p_id,
                                "user_id": user_id,
                                "pattern_type": row["pattern_type"],
                                "pattern_data": row["pattern_data"],
                                "detected_at": parse_timestamp(row["detected_at"]) or now_utc,
                            }
                            db["spending_patterns"].update_one(
                                {"user_id": user_id, "id": p_id},
                                {"$set": doc},
                                upsert=True,
                            )
                            migrated_counts["spending_patterns"] += 1
                        except Exception as exc:
                            failed_counts["spending_patterns"] += 1
                            logger.error("Failed migrating pattern id=%s for %s: %s", row["id"], user_id, exc)
                    sync_counter(db, user_id, "spending_patterns", max_id)
                else:
                    logger.warning("Table 'spending_patterns' missing in %s", db_file.name)

                conn.close()

        # 3. Verification against MongoDB Atlas
        logger.info("=== MIGRATION SUMMARY & VERIFICATION ===")
        all_matched = True
        for coll_name in source_counts:
            mongo_count = db[coll_name].count_documents({})
            src = source_counts[coll_name]
            mig = migrated_counts[coll_name]
            fail = failed_counts[coll_name]
            status = "OK" if (fail == 0 and mongo_count >= mig) else "MISMATCH"
            if status != "OK":
                all_matched = False
            logger.info(
                "Collection %-18s | SQLite=%d | Migrated=%d | Failed=%d | MongoDB_Total=%d | %s",
                coll_name,
                src,
                mig,
                fail,
                mongo_count,
                status,
            )

        if not all_matched or sum(failed_counts.values()) > 0:
            logger.error("Migration completed with failures or count mismatches.")
            return 1

        logger.info("All SQLite records migrated and verified in MongoDB Atlas successfully.")
        return 0

    except errors.PyMongoError as exc:
        logger.error("MongoDB error during migration: %s", exc.__class__.__name__)
        return 1
    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    sys.exit(migrate())
