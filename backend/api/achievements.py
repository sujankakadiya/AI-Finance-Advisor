# backend/api/achievements.py
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from backend.api.auth import get_current_user_dependency
from backend.database import get_db, get_next_sequence

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/achievements", tags=["achievements"])

BADGE_TITLES = {
    "tracking_streak_7": {
        "title": "7-Day Tracking Streak",
        "icon": "🔥",
        "desc": "Tracked expenses for 7 days",
    },
    "first_expense": {
        "title": "Getting Started",
        "icon": "🎯",
        "desc": "Added your first expense",
    },
    "big_spender": {
        "title": "Active Tracker",
        "icon": "📊",
        "desc": "Tracked 10+ expenses",
    },
    "category_explorer": {
        "title": "Category Explorer",
        "icon": "🗂️",
        "desc": "Used 5+ different categories",
    },
    "high_value": {
        "title": "Big Purchase",
        "icon": "💎",
        "desc": "Tracked expense over ₹5,000",
    },
    "budget_master": {
        "title": "Budget Master",
        "icon": "💰",
        "desc": "Stayed under all budgets",
    },
    "super_saver": {
        "title": "Super Saver",
        "icon": "🏆",
        "desc": "Saved 20%+ of income",
    },
}


@router.get("/all")
def get_achievements(current_user=Depends(get_current_user_dependency)):
    """Get user achievements."""
    try:
        db = get_db()
        rows = db["achievements"].find({"user_id": current_user.user_id}).sort("earned_at", -1)

        result = []
        for row in rows:
            badge_name = row["badge_name"]
            info = BADGE_TITLES.get(
                badge_name,
                {"title": badge_name, "icon": "🏅", "desc": "Achievement earned"},
            )
            earned_at = row.get("earned_at")
            if isinstance(earned_at, datetime):
                earned_at = earned_at.isoformat()

            result.append({
                "badge_name": badge_name,
                "badge_type": row["badge_type"],
                "title": info["title"],
                "icon": info["icon"],
                "description": info["desc"],
                "earned_at": earned_at,
            })

        return {"earned": result, "new": []}
    except Exception as e:
        logger.error("Error getting achievements: %s", e)
        return {"earned": [], "new": []}


@router.post("/test-award")
def test_award_achievement(current_user=Depends(get_current_user_dependency)):
    """Test endpoint to award a sample achievement."""
    try:
        db = get_db()
        user_id = current_user.user_id

        if db["achievements"].find_one({"user_id": user_id, "badge_name": "first_expense"}, {"_id": 1}):
            return {"message": "Test achievement already awarded"}

        db["achievements"].insert_one({
            "id": get_next_sequence(user_id, "achievements"),
            "user_id": user_id,
            "badge_name": "first_expense",
            "badge_type": "milestone",
            "earned_at": datetime.now(timezone.utc),
            "progress": 0,
        })

        return {"message": "Test achievement awarded successfully"}
    except Exception as e:
        logger.error("Error awarding test achievement: %s", e)
        return {"error": str(e)}
