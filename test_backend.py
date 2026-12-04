#!/usr/bin/env python3
"""
Verification script for backend modules, MongoDB Atlas connectivity, and auth utilities.
"""
import io
import sys
from pathlib import Path

if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).parent))


def test_imports():
    """Test if all backend modules can be imported."""
    try:
        print("Testing backend imports...")
        from backend.main import app  # noqa: F401
        print("✓ Main app imported successfully")

        from backend.database import close_db, get_db, init_db, test_connection  # noqa: F401
        print("✓ Database module imported successfully")

        from backend.auth import create_access_token, verify_token  # noqa: F401
        print("✓ Auth module imported successfully")

        from backend.api import achievements, ai, analysis, auth, budgets, dashboard, expenses, goals  # noqa: F401
        print("✓ All API modules imported successfully")

        from backend.models import Budget, Expense, SavingsGoal  # noqa: F401
        print("✓ Models imported successfully")

        from backend.utils import calculate_spending_score, detect_behavioral_patterns  # noqa: F401
        print("✓ Utils imported successfully")
        return True
    except Exception as e:
        print(f"❌ Import error: {e}")
        return False


def test_database():
    """Test MongoDB Atlas initialization and ping."""
    try:
        print("\nTesting MongoDB Atlas connection and indexes...")
        from backend.database import close_db, init_db, test_connection

        init_db()
        ok = test_connection()
        close_db()
        if ok:
            print("✓ MongoDB Atlas connected and indexes ensured")
            return True
        print("❌ MongoDB ping returned False")
        return False
    except Exception as e:
        print(f"❌ Database error: {e}")
        return False


def test_auth():
    """Test authentication functions."""
    try:
        print("\nTesting authentication...")
        from backend.auth import create_access_token, get_password_hash, verify_password, verify_token

        password = "TestPassword@123"
        hashed = get_password_hash(password)
        if verify_password(password, hashed):
            print("✓ Password hashing works")
        else:
            print("❌ Password hashing failed")
            return False

        token = create_access_token({"sub": "test_user", "email": "test@example.com"})
        decoded = verify_token(token)
        if token and decoded and decoded.user_id == "test_user":
            print("✓ JWT token creation and verification work")
        else:
            print("❌ JWT token verification failed")
            return False

        return True
    except Exception as e:
        print(f"❌ Auth error: {e}")
        return False


if __name__ == "__main__":
    print("Starting backend tests...\n")

    success = True
    success &= test_imports()
    success &= test_database()
    success &= test_auth()

    if success:
        print("\n✅ All backend smoke tests passed!")
    else:
        print("\n❌ Some tests failed. Please check the errors above.")
        sys.exit(1)
