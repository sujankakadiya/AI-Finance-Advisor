# backend/database.py
"""
Reusable MongoDB Atlas connection and index management module for AI Finance Advisor.
Uses a single PyMongo MongoClient instance shared across the FastAPI application.
"""

import logging
import os
from pathlib import Path
from typing import Optional

import certifi
from dotenv import load_dotenv
from pymongo import ASCENDING, MongoClient, ReturnDocument, errors
from pymongo.collection import Collection
from pymongo.database import Database

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / "key.env")
load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_DATABASE_NAME = "AI_Finance_Advisor"

_client: Optional[MongoClient] = None
_indexes_initialized: bool = False


def _get_mongodb_url() -> str:
    url = os.getenv("MONGODB_URL", "").strip()
    if not url:
        raise RuntimeError("MONGODB_URL environment variable is not configured.")
    return url


def _get_database_name() -> str:
    return os.getenv("MONGODB_DATABASE", DEFAULT_DATABASE_NAME).strip() or DEFAULT_DATABASE_NAME


def get_client() -> MongoClient:
    """Return the singleton MongoClient, creating it lazily if needed."""
    global _client
    if _client is None:
        mongodb_url = _get_mongodb_url()
        client_kwargs = {
            "serverSelectionTimeoutMS": int(os.getenv("MONGODB_SERVER_TIMEOUT_MS", "10000")),
            "connectTimeoutMS": int(os.getenv("MONGODB_CONNECT_TIMEOUT_MS", "10000")),
            "socketTimeoutMS": int(os.getenv("MONGODB_SOCKET_TIMEOUT_MS", "20000")),
            "maxPoolSize": int(os.getenv("MONGODB_MAX_POOL_SIZE", "50")),
            "retryWrites": True,
        }
        if mongodb_url.startswith("mongodb+srv://") or "tls=true" in mongodb_url.lower():
            client_kwargs["tlsCAFile"] = certifi.where()

        _client = MongoClient(mongodb_url, **client_kwargs)
        logger.info("MongoDB client initialized for database '%s'.", _get_database_name())
    return _client


def get_db() -> Database:
    """Return the configured MongoDB database instance."""
    client = get_client()
    return client[_get_database_name()]


def get_collection(name: str) -> Collection:
    """Return a collection handle from the configured MongoDB database."""
    return get_db()[name]


def test_connection() -> bool:
    """Verify MongoDB Atlas connectivity via ping without exposing credentials."""
    try:
        client = get_client()
        client.admin.command("ping")
        return True
    except Exception as exc:
        logger.error("MongoDB connectivity check failed (%s).", exc.__class__.__name__)
        return False


def ensure_indexes() -> None:
    """Create all required indexes idempotently."""
    global _indexes_initialized
    if _indexes_initialized:
        return

    db = get_db()

    # Users
    db["users"].create_index([("email", ASCENDING)], unique=True, name="idx_users_email_unique")
    db["users"].create_index([("user_id", ASCENDING)], unique=True, name="idx_users_user_id_unique")

    # User sessions (with TTL auto-expiration on expires_at)
    db["user_sessions"].create_index(
        [("session_id", ASCENDING)], unique=True, name="idx_sessions_session_id_unique"
    )
    db["user_sessions"].create_index([("user_id", ASCENDING)], name="idx_sessions_user_id")
    db["user_sessions"].create_index(
        [("expires_at", ASCENDING)], expireAfterSeconds=0, name="idx_sessions_expires_ttl"
    )

    # Expenses
    db["expenses"].create_index(
        [("user_id", ASCENDING), ("id", ASCENDING)], unique=True, name="idx_expenses_user_id_id_unique"
    )
    db["expenses"].create_index([("user_id", ASCENDING), ("date", ASCENDING)], name="idx_expenses_user_id_date")

    # Budgets
    db["budgets"].create_index(
        [("user_id", ASCENDING), ("category", ASCENDING)], unique=True, name="idx_budgets_user_id_category_unique"
    )
    db["budgets"].create_index(
        [("user_id", ASCENDING), ("id", ASCENDING)], unique=True, name="idx_budgets_user_id_id_unique"
    )

    # Savings goals
    db["savings_goals"].create_index(
        [("user_id", ASCENDING), ("id", ASCENDING)], unique=True, name="idx_goals_user_id_id_unique"
    )

    # Achievements
    db["achievements"].create_index(
        [("user_id", ASCENDING), ("badge_name", ASCENDING)],
        unique=True,
        name="idx_achievements_user_id_badge_unique",
    )
    db["achievements"].create_index(
        [("user_id", ASCENDING), ("id", ASCENDING)], unique=True, name="idx_achievements_user_id_id_unique"
    )

    # Spending patterns
    db["spending_patterns"].create_index(
        [("user_id", ASCENDING), ("id", ASCENDING)], unique=True, name="idx_patterns_user_id_id_unique"
    )
    db["spending_patterns"].create_index(
        [("user_id", ASCENDING), ("detected_at", ASCENDING)], name="idx_patterns_user_id_detected_at"
    )

    _indexes_initialized = True
    logger.info("MongoDB indexes ensured on database '%s'.", db.name)


def init_db() -> None:
    """Initialize MongoDB connection, verify connectivity, and ensure indexes."""
    try:
        client = get_client()
        client.admin.command("ping")
        ensure_indexes()
        logger.info("MongoDB database '%s' initialized successfully.", _get_database_name())
    except errors.PyMongoError as exc:
        logger.error("MongoDB initialization error (%s).", exc.__class__.__name__)
        raise
    except Exception as exc:
        logger.error("Database initialization error (%s).", exc.__class__.__name__)
        raise


def close_db() -> None:
    """Close the singleton MongoClient on application shutdown."""
    global _client, _indexes_initialized
    if _client is not None:
        _client.close()
        _client = None
        _indexes_initialized = False
        logger.info("MongoDB client closed.")


def get_next_sequence(user_id: str, collection_name: str) -> int:
    """Atomically generate the next per-user integer ID for API/frontend compatibility."""
    db = get_db()
    counter = db["counters"].find_one_and_update(
        {"_id": f"{user_id}:{collection_name}"},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return int(counter["seq"])
