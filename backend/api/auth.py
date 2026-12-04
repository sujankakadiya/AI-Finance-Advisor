# backend/api/auth.py
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from pymongo import errors as pymongo_errors

from backend.auth import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    Token,
    create_access_token,
    get_password_hash,
    verify_password,
    verify_token,
)
from backend.database import get_db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["authentication"])
security = HTTPBearer()


class GoogleAuthRequest(BaseModel):
    token: str


class SignupRequest(BaseModel):
    email: str
    password: str
    full_name: Optional[str] = None


class LoginRequest(BaseModel):
    email: str
    password: str


def _create_user_session(user_id: str, email: str) -> str:
    """Create a JWT token and persist the session in MongoDB user_sessions."""
    db = get_db()
    session_id = str(uuid.uuid4())
    now_utc = datetime.now(timezone.utc)
    expires_delta = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    expires_at = now_utc + expires_delta

    access_token = create_access_token(
        data={"sub": user_id, "email": email, "sid": session_id},
        expires_delta=expires_delta,
    )

    db["user_sessions"].insert_one({
        "session_id": session_id,
        "user_id": user_id,
        "access_token": access_token,
        "created_at": now_utc,
        "expires_at": expires_at,
    })

    return access_token


@router.post("/signup")
def signup(signup_request: SignupRequest):
    """Create new user with email/password."""
    try:
        email = signup_request.email.strip().lower()
        if not email or "@" not in email:
            raise HTTPException(status_code=400, detail="Valid email is required")

        password = signup_request.password

        if len(password) < 8:
            raise HTTPException(status_code=400, detail="Password must be at least 8 characters")
        if len(password) > 20:
            raise HTTPException(status_code=400, detail="Password must not exceed 20 characters")
        if not any(char.isdigit() for char in password):
            raise HTTPException(status_code=400, detail="Password must contain at least one number")
        if not re.search(r'[!@#$%^&*()_+\-=\[\]{};\':"\\|,.<>\/?]', password):
            raise HTTPException(status_code=400, detail="Password must contain at least one special character")
        if not any(char.isupper() for char in password):
            raise HTTPException(status_code=400, detail="Password must contain at least one uppercase letter")
        if not any(char.islower() for char in password):
            raise HTTPException(status_code=400, detail="Password must contain at least one lowercase letter")

        db = get_db()
        users_col = db["users"]

        if users_col.find_one({"email": email}, {"_id": 1}):
            raise HTTPException(status_code=400, detail="Email already registered")

        user_id = str(uuid.uuid4())
        hashed_password = get_password_hash(password)
        now_utc = datetime.now(timezone.utc)

        users_col.insert_one({
            "user_id": user_id,
            "email": email,
            "full_name": signup_request.full_name,
            "picture": None,
            "hashed_password": hashed_password,
            "created_at": now_utc,
            "last_login": now_utc,
        })

        access_token = _create_user_session(user_id, email)

        return Token(
            access_token=access_token,
            token_type="bearer",
            user_id=user_id,
            email=email,
        )

    except HTTPException:
        raise
    except pymongo_errors.DuplicateKeyError:
        raise HTTPException(status_code=400, detail="Email already registered")
    except pymongo_errors.PyMongoError as e:
        logger.error("Database error in signup (%s)", e.__class__.__name__)
        raise HTTPException(status_code=500, detail="Database error")
    except Exception as e:
        logger.error("Signup error (%s)", e.__class__.__name__)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/login")
def login(login_request: LoginRequest):
    """Login with email/password."""
    try:
        email = login_request.email.strip().lower()
        db = get_db()
        users_col = db["users"]

        user = users_col.find_one(
            {"email": email},
            {"user_id": 1, "email": 1, "full_name": 1, "hashed_password": 1},
        )

        if not user:
            raise HTTPException(status_code=401, detail="Invalid credentials")

        if not verify_password(login_request.password, user["hashed_password"]):
            raise HTTPException(status_code=401, detail="Invalid credentials")

        now_utc = datetime.now(timezone.utc)
        users_col.update_one(
            {"user_id": user["user_id"]},
            {"$set": {"last_login": now_utc}},
        )

        access_token = _create_user_session(user["user_id"], user["email"])

        return Token(
            access_token=access_token,
            token_type="bearer",
            user_id=user["user_id"],
            email=user["email"],
        )

    except HTTPException:
        raise
    except pymongo_errors.PyMongoError as e:
        logger.error("Database error in login (%s)", e.__class__.__name__)
        raise HTTPException(status_code=500, detail="Database error")
    except Exception as e:
        logger.error("Login error (%s)", e.__class__.__name__)
        raise HTTPException(status_code=500, detail="Internal server error")


def get_current_user_dependency(token: HTTPAuthorizationCredentials = Depends(security)):
    """Verify JWT token and active user session."""
    token_data = verify_token(token.credentials)
    if not token_data:
        raise HTTPException(status_code=401, detail="Invalid token")

    if token_data.session_id:
        try:
            db = get_db()
            session = db["user_sessions"].find_one(
                {"session_id": token_data.session_id, "user_id": token_data.user_id},
                {"expires_at": 1},
            )
            if not session:
                raise HTTPException(status_code=401, detail="Session expired or logged out")

            expires_at = session.get("expires_at")
            if expires_at:
                if expires_at.tzinfo is None:
                    expires_at = expires_at.replace(tzinfo=timezone.utc)
                if expires_at <= datetime.now(timezone.utc):
                    db["user_sessions"].delete_one({"session_id": token_data.session_id})
                    raise HTTPException(status_code=401, detail="Session expired")
        except HTTPException:
            raise
        except pymongo_errors.PyMongoError as e:
            logger.error("Database error verifying session (%s)", e.__class__.__name__)
            raise HTTPException(status_code=500, detail="Database error")

    return token_data


@router.post("/logout")
def logout(current_user=Depends(get_current_user_dependency)):
    """Revoke current user session in MongoDB."""
    try:
        db = get_db()
        if current_user.session_id:
            db["user_sessions"].delete_one(
                {"session_id": current_user.session_id, "user_id": current_user.user_id}
            )
        return {"status": "success", "message": "Logged out successfully"}
    except pymongo_errors.PyMongoError as e:
        logger.error("Database error in logout (%s)", e.__class__.__name__)
        raise HTTPException(status_code=500, detail="Database error")


@router.get("/me")
def get_current_user(current_user=Depends(get_current_user_dependency)):
    """Get current user info."""
    try:
        db = get_db()
        user = db["users"].find_one(
            {"user_id": current_user.user_id},
            {"_id": 0, "hashed_password": 0},
        )

        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        return {
            "user_id": user["user_id"],
            "email": user["email"],
            "full_name": user.get("full_name"),
            "picture": user.get("picture"),
            "created_at": user.get("created_at"),
            "last_login": user.get("last_login"),
        }

    except HTTPException:
        raise
    except pymongo_errors.PyMongoError as e:
        logger.error("Database error in get_current_user (%s)", e.__class__.__name__)
        raise HTTPException(status_code=500, detail="Database error")
    except Exception as e:
        logger.error("Get user error (%s)", e.__class__.__name__)
        raise HTTPException(status_code=500, detail="Internal server error")
