# backend/api/dashboard.py
import logging
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends

from backend.api.auth import get_current_user_dependency
from backend.database import get_db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats")
def get_dashboard_stats(current_user=Depends(get_current_user_dependency)):
    """Get comprehensive dashboard statistics for the authenticated user."""
    try:
        db = get_db()
        user_id = current_user.user_id

        # Total expenses
        total_agg = list(
            db["expenses"].aggregate([
                {"$match": {"user_id": user_id}},
                {"$group": {"_id": None, "total": {"$sum": "$amount"}}},
            ])
        )
        total_expenses = float(total_agg[0]["total"]) if total_agg else 0.0

        # This month
        current_month = datetime.now().strftime("%Y-%m")
        month_agg = list(
            db["expenses"].aggregate([
                {"$match": {"user_id": user_id, "date": {"$regex": f"^{current_month}"}}},
                {"$group": {"_id": None, "total": {"$sum": "$amount"}}},
            ])
        )
        month_expenses = float(month_agg[0]["total"]) if month_agg else 0.0

        # Categories count
        category_count = len(db["expenses"].distinct("category", {"user_id": user_id}))

        # Recent transactions (last 7 days)
        week_ago = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
        recent_count = db["expenses"].count_documents(
            {"user_id": user_id, "date": {"$gte": week_ago}}
        )

        # Counts for budgets, goals, and achievements
        budget_count = db["budgets"].count_documents({"user_id": user_id})
        goals_count = db["savings_goals"].count_documents({"user_id": user_id})
        achievements_count = db["achievements"].count_documents({"user_id": user_id})

        return {
            "total_expenses": total_expenses,
            "month_expenses": month_expenses,
            "category_count": category_count,
            "recent_count": recent_count,
            "budget_count": budget_count,
            "goals_count": goals_count,
            "achievements_count": achievements_count,
        }
    except Exception as e:
        logger.error("Error getting dashboard stats: %s", e)
        return {
            "total_expenses": 0.0,
            "month_expenses": 0.0,
            "category_count": 0,
            "recent_count": 0,
            "budget_count": 0,
            "goals_count": 0,
            "achievements_count": 0,
        }
