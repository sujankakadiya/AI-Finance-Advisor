# backend/auth.py  login, password security and token system handle
import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional, Dict, Any

import jwt
from dotenv import load_dotenv
from google.auth.exceptions import GoogleAuthError
from pydantic import BaseModel

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / "key.env")
load_dotenv(PROJECT_ROOT / ".env")

# =========================
# PASSWORD HASHING (PBKDF2-HMAC-SHA256)
# =========================


def get_password_hash(password: str) -> str:
    """Hash password with PBKDF2-HMAC-SHA256 and random 16-byte hex salt."""
    salt = secrets.token_hex(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000
    )
    return salt + password_hash.hex()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify plain password against stored salted PBKDF2-HMAC-SHA256 hash."""
    try:
        salt = hashed_password[:32]
        stored_hash = hashed_password[32:]
        password_hash = hashlib.pbkdf2_hmac(
            "sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 100000
        )
        return secrets.compare_digest(password_hash.hex(), stored_hash)
    except Exception:
        return False


# =========================
# JWT CONFIG
# =========================
SECRET_KEY = os.getenv("JWT_SECRET_KEY") or secrets.token_urlsafe(32)
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))


# =========================
# MODELS
# =========================
class Token(BaseModel):
    access_token: str
    token_type: str
    user_id: str
    email: str


class TokenData(BaseModel):
    user_id: Optional[str] = None
    email: Optional[str] = None
    session_id: Optional[str] = None


class User(BaseModel):
    user_id: str
    email: str
    full_name: Optional[str] = None
    picture: Optional[str] = None
    created_at: Optional[datetime] = None
    last_login: Optional[datetime] = None


# =========================
# JWT FUNCTIONS
# =========================
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str) -> Optional[TokenData]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        email = payload.get("email")
        session_id = payload.get("sid")

        if not user_id or not email:
            return None

        return TokenData(user_id=user_id, email=email, session_id=session_id)
    except jwt.PyJWTError:
        return None


# =========================
# GOOGLE AUTH (SIMPLIFIED FOR DEMO)
# =========================
def verify_google_token(token: str) -> Optional[Dict[str, Any]]:
    """Simplified Google token verification for demo purposes."""
    try:
        if token == "demo_google_token":
            return {
                "user_id": "google_demo_user",
                "email": "user@gmail.com",
                "full_name": "Google Demo User",
                "picture": "https://via.placeholder.com/100",
                "email_verified": True,
            }

        return None

    except (ValueError, GoogleAuthError) as e:
        print("Google token error:", e)
        return None
