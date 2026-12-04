# backend/main.py
import logging
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

# Add the parent directory to Python path so we can import backend modules
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv

# Load environment variables before importing backend modules
load_dotenv(PROJECT_ROOT / "key.env")
load_dotenv(PROJECT_ROOT / ".env")

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer

from backend.database import close_db, init_db, test_connection
from backend.api.achievements import router as achievements_router
from backend.api.ai import router as ai_router
from backend.api.analysis import router as analysis_router
from backend.api.auth import router as auth_router
from backend.api.budgets import router as budgets_router
from backend.api.dashboard import router as dashboard_router
from backend.api.expenses import router as expenses_router
from backend.api.goals import router as goals_router

# Configure logging for debugging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configure API Keys status (never log secret values)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")

print("GROQ KEY LOADED:", bool(GROQ_API_KEY))
print("GOOGLE CLIENT ID LOADED:", bool(GOOGLE_CLIENT_ID))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage MongoDB startup initialization and shutdown cleanup."""
    init_db()
    yield
    close_db()


app = FastAPI(title="Advanced Expense Tracker API", lifespan=lifespan)

# ---------------- CORS ----------------
# Set ALLOWED_ORIGINS in production (comma-separated, e.g. https://your-app.vercel.app)
raw_origins = os.getenv("ALLOWED_ORIGINS", "*").strip()
if raw_origins == "*" or not raw_origins:
    cors_origins = ["*"]
    cors_credentials = False
else:
    cors_origins = [origin.strip().rstrip("/") for origin in raw_origins.split(",") if origin.strip()]
    cors_credentials = True

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=cors_credentials,
)

security = HTTPBearer()


def get_current_user(token: str = Depends(security)):
    from backend.auth import verify_token

    token_data = verify_token(token.credentials)
    if not token_data:
        raise HTTPException(status_code=401, detail="Invalid token")
    return token_data


# Include routers
app.include_router(auth_router)
app.include_router(expenses_router)
app.include_router(budgets_router)
app.include_router(goals_router)
app.include_router(ai_router)
app.include_router(analysis_router)
app.include_router(achievements_router)
app.include_router(dashboard_router)


@app.get("/")
def read_root():
    return {"message": "Advanced Expense Tracker API", "status": "running"}


@app.get("/health")
def health_check():
    db_ok = test_connection()
    return {
        "status": "healthy" if db_ok else "degraded",
        "service": "Expense Tracker API",
        "database": "MongoDB Atlas",
        "db_connected": db_ok,
        "ai_provider": "Groq (Llama 3.1)",
        "ai_enabled": bool(GROQ_API_KEY),
        "auth_enabled": bool(GOOGLE_CLIENT_ID),
    }


if __name__ == "__main__":
    import uvicorn

    logger.info("Starting Advanced Expense Tracker API...")
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host=host, port=port)
