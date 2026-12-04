# backend/api/budgets.py
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from backend.api.auth import get_current_user_dependency
from backend.database import get_db, get_next_sequence
from backend.models import Budget

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/budgets", tags=["budgets"])


@router.post("/set")
def set_budget(budget: Budget, current_user=Depends(get_current_user_dependency)):
    """Set monthly budget for a category."""
    try:
        db = get_db()
        now_utc = datetime.now(timezone.utc)
        existing = db["budgets"].find_one(
            {"user_id": current_user.user_id, "category": budget.category},
            {"_id": 1},
        )

        if existing:
            db["budgets"].update_one(
                {"user_id": current_user.user_id, "category": budget.category},
                {
                    "$set": {
                        "monthly_budget": float(budget.monthly_budget),
                        "updated_at": now_utc,
                    }
                },
            )
        else:
            budget_id = get_next_sequence(current_user.user_id, "budgets")
            db["budgets"].insert_one({
                "id": budget_id,
                "user_id": current_user.user_id,
                "category": budget.category,
                "monthly_budget": float(budget.monthly_budget),
                "created_at": now_utc,
                "updated_at": now_utc,
            })

        return {"status": "success", "message": f"Budget set for {budget.category}"}
    except Exception as e:
        logger.error("Error setting budget: %s", e)
        raise HTTPException(status_code=500, detail="Failed to set budget")


@router.get("/all")
def get_budgets(current_user=Depends(get_current_user_dependency)):
    """Get all budgets with current-month spending breakdown."""
    try:
        db = get_db()
        budgets = list(db["budgets"].find({"user_id": current_user.user_id}))

        current_month = datetime.now().strftime("%Y-%m")
        pipeline = [
            {
                "$match": {
                    "user_id": current_user.user_id,
                    "date": {"$regex": f"^{current_month}"},
                }
            },
            {"$group": {"_id": "$category", "total": {"$sum": "$amount"}}},
        ]
        spending_rows = list(db["expenses"].aggregate(pipeline))
        spending = {row["_id"]: float(row["total"]) for row in spending_rows}

        result = []
        for budget in budgets:
            category = budget["category"]
            spent = spending.get(category, 0.0)
            budget_amount = float(budget["monthly_budget"])
            remaining = max(0.0, budget_amount - spent)
            percentage = min(100.0, (spent / budget_amount * 100.0) if budget_amount > 0 else 0.0)

            result.append({
                "category": category,
                "budget": budget_amount,
                "spent": spent,
                "remaining": remaining,
                "percentage": round(percentage, 1),
                "status": "over" if spent > budget_amount else "under",
            })

        return result
    except Exception as e:
        logger.error("Error getting budgets: %s", e)
        raise HTTPException(status_code=500, detail="Failed to fetch budgets")


@router.delete("/delete/{category}")
def delete_budget(category: str, current_user=Depends(get_current_user_dependency)):
    """Delete a budget."""
    try:
        db = get_db()
        res = db["budgets"].delete_one({"user_id": current_user.user_id, "category": category})

        if res.deleted_count == 0:
            raise HTTPException(status_code=404, detail=f"No budget found for {category}")

        return {"status": "success", "message": f"Budget for {category} deleted"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error deleting budget: %s", e)
        raise HTTPException(status_code=500, detail="Failed to delete budget")
