#!/usr/bin/env python3
"""
Check users in the MongoDB AI_Finance_Advisor database
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from backend.database import close_db, get_db


def check_users():
    """Check all users in MongoDB users collection."""
    try:
        db = get_db()
        users = list(
            db["users"].find(
                {},
                {"_id": 0, "user_id": 1, "email": 1, "full_name": 1, "created_at": 1},
            )
        )

        print(f"\n{'='*60}")
        print(f"Total users in MongoDB: {len(users)}")
        print(f"{'='*60}\n")

        if not users:
            print("No users found in database.")
        else:
            print("Users found:")
            for user in users:
                print(f"\nEmail: {user.get('email')}")
                print(f"   User ID: {user.get('user_id')}")
                print(f"   Name: {user.get('full_name') or 'Not set'}")
                print(f"   Created: {user.get('created_at')}")

        print(f"\n{'='*60}\n")
    except Exception as e:
        print(f"Database error: {e}")
    finally:
        close_db()


if __name__ == "__main__":
    check_users()
