# backend/api/goals.py
import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.api.auth import get_current_user_dependency
from backend.database import get_db, get_next_sequence

logger = logging.getLogger(__name__)


class SavingsGoal(BaseModel):
    name: str
    target_amount: float
    current_amount: Optional[float] = 0
    deadline: Optional[str] = None


class UpdateGoal(BaseModel):
    current_amount: float


router = APIRouter(prefix="/goals", tags=["goals"])


@router.post("/add")
def add_savings_goal(goal: SavingsGoal, current_user=Depends(get_current_user_dependency)):
    """Add a new savings goal."""
    try:
        db = get_db()
        now_utc = datetime.now(timezone.utc)
        goal_id = get_next_sequence(current_user.user_id, "savings_goals")

        db["savings_goals"].insert_one({
            "id": goal_id,
            "user_id": current_user.user_id,
            "name": goal.name,
            "target_amount": float(goal.target_amount),
            "current_amount": float(goal.current_amount or 0.0),
            "deadline": goal.deadline,
            "created_at": now_utc,
            "updated_at": now_utc,
        })

        logger.info(
            "Added savings goal for user %s: %s - Target: %s",
            current_user.user_id,
            goal.name,
            goal.target_amount,
        )
        return {
            "status": "success",
            "message": "Savings goal added",
            "goal_id": goal_id,
        }
    except Exception as e:
        logger.error("Error adding savings goal: %s", e)
        raise HTTPException(status_code=500, detail="Failed to add savings goal")


@router.get("/all")
def get_savings_goals(current_user=Depends(get_current_user_dependency)):
    """Get all savings goals."""
    try:
        db = get_db()
        goals = list(db["savings_goals"].find({"user_id": current_user.user_id}).sort("id", 1))

        if not goals:
            return []

        result = []
        for goal in goals:
            try:
                target = float(goal["target_amount"])
                current = float(goal.get("current_amount") or 0.0)
                percentage = (current / target * 100) if target > 0 else 0.0

                days_left = None
                deadline_val = goal.get("deadline")

                if deadline_val:
                    try:
                        deadline_date = datetime.strptime(deadline_val, "%Y-%m-%d").date()
                        today = datetime.now().date()
                        days_left = (deadline_date - today).days
                        if days_left < 0:
                            days_left = 0
                    except Exception as date_error:
                        logger.warning("Error parsing deadline for goal %s: %s", goal.get("id"), date_error)
                        days_left = None

                needed_per_day = 0
                if current < target:
                    if days_left is not None:
                        needed_per_day = round((target - current) / max(1, days_left), 2)
                    else:
                        # Default to a 30-day pace when no deadline is set
                        needed_per_day = round((target - current) / 30, 2)

                result.append({
                    "id": int(goal["id"]),
                    "name": goal["name"],
                    "target": target,
                    "current": current,
                    "percentage": round(percentage, 1),
                    "days_left": days_left,
                    "needed_per_day": needed_per_day,
                    "deadline": deadline_val if deadline_val else None,
                })
            except Exception as e:
                logger.error("Error processing goal %s: %s", goal.get("id"), e)
                continue

        return result
    except Exception as e:
        logger.error("Error getting savings goals: %s", e)
        return []


@router.post("/update/{goal_id}")
def update_savings_goal(goal_id: int, update: UpdateGoal, current_user=Depends(get_current_user_dependency)):
    """Update savings goal progress."""
    try:
        db = get_db()
        res = db["savings_goals"].update_one(
            {"user_id": current_user.user_id, "id": goal_id},
            {
                "$set": {
                    "current_amount": float(update.current_amount),
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )

        if res.matched_count == 0:
            raise HTTPException(status_code=404, detail="Goal not found")

        logger.info(
            "Updated goal %s for user %s with current amount: %s",
            goal_id,
            current_user.user_id,
            update.current_amount,
        )
        return {
            "status": "success",
            "message": "Goal updated successfully",
            "goal_id": goal_id,
            "current_amount": update.current_amount,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error updating goal %s: %s", goal_id, e)
        raise HTTPException(status_code=500, detail="Failed to update goal")


@router.put("/update-custom/{goal_id}")
def update_goal_custom(goal_id: int, update: UpdateGoal, current_user=Depends(get_current_user_dependency)):
    """Update goal with custom amount (for adding/deducting)."""
    try:
        db = get_db()
        goal = db["savings_goals"].find_one(
            {"user_id": current_user.user_id, "id": goal_id},
            {"current_amount": 1},
        )

        if not goal:
            raise HTTPException(status_code=404, detail="Goal not found")

        current_amount = float(goal.get("current_amount") or 0.0)
        new_amount = max(0.0, float(update.current_amount))

        db["savings_goals"].update_one(
            {"user_id": current_user.user_id, "id": goal_id},
            {
                "$set": {
                    "current_amount": new_amount,
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )

        logger.info("Updated goal %s for user %s: %s -> %s", goal_id, current_user.user_id, current_amount, new_amount)
        return {
            "status": "success",
            "message": "Goal updated successfully",
            "goal_id": goal_id,
            "previous_amount": current_amount,
            "new_amount": new_amount,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error updating goal %s: %s", goal_id, e)
        raise HTTPException(status_code=500, detail="Failed to update goal")


@router.delete("/delete/{goal_id}")
def delete_goal(goal_id: int, current_user=Depends(get_current_user_dependency)):
    """Delete a savings goal."""
    try:
        db = get_db()
        goal = db["savings_goals"].find_one(
            {"user_id": current_user.user_id, "id": goal_id},
            {"name": 1},
        )

        if not goal:
            raise HTTPException(status_code=404, detail="Goal not found")

        res = db["savings_goals"].delete_one({"user_id": current_user.user_id, "id": goal_id})
        if res.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Goal not found")

        logger.info("Deleted goal ID: %s for user %s - Name: %s", goal_id, current_user.user_id, goal["name"])
        return {
            "status": "success",
            "message": f"Goal '{goal['name']}' deleted successfully",
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error deleting goal: %s", e)
        raise HTTPException(status_code=500, detail="Failed to delete goal")


@router.get("/stats")
def get_goals_stats(current_user=Depends(get_current_user_dependency)):
    """Get statistics about savings goals."""
    try:
        db = get_db()
        goals = list(db["savings_goals"].find({"user_id": current_user.user_id}))

        total_goals = len(goals)
        completed_goals = sum(
            1 for g in goals if float(g.get("current_amount") or 0.0) >= float(g.get("target_amount") or 0.0)
        )
        total_target = sum(float(g.get("target_amount") or 0.0) for g in goals)
        total_current = sum(float(g.get("current_amount") or 0.0) for g in goals)
        overall_percentage = (total_current / total_target * 100.0) if total_target > 0 else 0.0

        return {
            "total_goals": total_goals,
            "completed_goals": completed_goals,
            "total_target": total_target,
            "total_current": total_current,
            "overall_percentage": round(overall_percentage, 1),
            "remaining_amount": total_target - total_current,
        }
    except Exception as e:
        logger.error("Error getting goals stats: %s", e)
        return {
            "total_goals": 0,
            "completed_goals": 0,
            "total_target": 0,
            "total_current": 0,
            "overall_percentage": 0,
            "remaining_amount": 0,
        }
