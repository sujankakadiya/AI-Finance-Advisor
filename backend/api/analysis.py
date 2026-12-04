# backend/api/analysis.py
import calendar
import logging
from datetime import datetime

from fastapi import APIRouter, Depends

from backend.api.auth import get_current_user_dependency
from backend.database import get_db
from backend.utils import (
    calculate_spending_score,
    detect_behavioral_patterns,
    get_heatmap_data,
    predict_future_expenses,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/analysis", tags=["analysis"])


def _fetch_user_expenses(user_id: str, sort_dir: int = 1, limit: int = 0) -> list:
    db = get_db()
    cursor = db["expenses"].find({"user_id": user_id}).sort([("date", sort_dir), ("id", sort_dir)])
    if limit > 0:
        cursor = cursor.limit(limit)
    return [
        [
            int(doc["id"]),
            doc["date"],
            doc["category"],
            float(doc["amount"]),
            doc.get("description") or "",
        ]
        for doc in cursor
    ]


@router.get("/heatmap")
def get_heatmap_data_api(
    year: int = None,
    month: int = None,
    current_user=Depends(get_current_user_dependency),
):
    """Get data for calendar heatmap."""
    try:
        y = int(year) if year else datetime.now().year
        m = int(month) if month else datetime.now().month

        expenses = _fetch_user_expenses(current_user.user_id)
        return get_heatmap_data(expenses, y, m)
    except Exception as e:
        logger.error("Error getting heatmap data: %s", e)
        y = int(year) if year else datetime.now().year
        m = int(month) if month else datetime.now().month
        return {
            "year": y,
            "month": m,
            "month_name": f"{calendar.month_name[m]} {y}",
            "heatmap": [],
            "max_amount": 0,
        }


@router.get("/predictions")
def get_spending_predictions(
    months: int = 3,
    current_user=Depends(get_current_user_dependency),
):
    """Get future spending predictions."""
    try:
        expenses = _fetch_user_expenses(current_user.user_id, sort_dir=1)
        return predict_future_expenses(expenses, months)
    except Exception as e:
        logger.error("Error getting predictions: %s", e)
        return []


@router.get("/patterns")
def get_behavioral_patterns(current_user=Depends(get_current_user_dependency)):
    """Detect behavioral spending patterns."""
    try:
        expenses = _fetch_user_expenses(current_user.user_id, sort_dir=-1, limit=100)
        return detect_behavioral_patterns(expenses)
    except Exception as e:
        logger.error("Error getting patterns: %s", e)
        return []


@router.get("/score")
def get_spending_score(current_user=Depends(get_current_user_dependency)):
    """Calculate spending health score."""
    try:
        expenses = _fetch_user_expenses(current_user.user_id)
        score = calculate_spending_score(expenses)

        if score >= 80:
            rating = "Excellent"
            color = "#10b981"
        elif score >= 60:
            rating = "Good"
            color = "#3b82f6"
        elif score >= 40:
            rating = "Fair"
            color = "#f59e0b"
        else:
            rating = "Needs Improvement"
            color = "#ef4444"

        return {
            "score": score,
            "rating": rating,
            "color": color,
            "max_score": 100,
        }
    except Exception as e:
        logger.error("Error getting spending score: %s", e)
        return {
            "score": 70,
            "rating": "Good",
            "color": "#3b82f6",
            "max_score": 100,
        }
