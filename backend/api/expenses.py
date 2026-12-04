# backend/api/expenses.py
import logging
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException

from backend.api.auth import get_current_user_dependency
from backend.database import get_db, get_next_sequence
from backend.models import Expense, NaturalLanguageQuery
from backend.utils import check_and_award_achievements, parse_natural_language_query

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/expenses", tags=["expenses"])


def _doc_to_expense_list(doc: dict) -> list:
    return [
        int(doc["id"]),
        doc["date"],
        doc["category"],
        float(doc["amount"]),
        doc.get("description") or "",
        1 if doc.get("is_recurring") else 0,
    ]


@router.post("/add")
def add_expense(exp: Expense, current_user=Depends(get_current_user_dependency)):
    """Add a new expense."""
    try:
        db = get_db()
        now_utc = datetime.now(timezone.utc)
        exp_id = get_next_sequence(current_user.user_id, "expenses")

        db["expenses"].insert_one({
            "id": exp_id,
            "user_id": current_user.user_id,
            "date": exp.date,
            "category": exp.category,
            "amount": float(exp.amount),
            "description": exp.description,
            "is_recurring": bool(exp.is_recurring),
            "created_at": now_utc,
            "updated_at": now_utc,
        })

        docs = list(
            db["expenses"]
            .find({"user_id": current_user.user_id})
            .sort([("date", -1), ("id", -1)])
        )
        expenses = [
            [d["id"], d["date"], d["category"], float(d["amount"]), d.get("description") or ""]
            for d in docs
        ]

        new_achievements = check_and_award_achievements(expenses, current_user.user_id)

        logger.info("Added expense for user %s: %s - ₹%s", current_user.user_id, exp.category, exp.amount)

        response = {"status": "success", "message": "Expense added successfully", "id": exp_id}
        if new_achievements:
            response["new_achievements"] = new_achievements

        return response
    except Exception as e:
        logger.error("Error adding expense: %s", e)
        raise HTTPException(status_code=500, detail="Failed to add expense")


@router.get("/all")
def get_expenses(current_user=Depends(get_current_user_dependency)):
    """Get all expenses sorted by date (newest first)."""
    try:
        db = get_db()
        docs = db["expenses"].find({"user_id": current_user.user_id}).sort([("date", -1), ("id", -1)])
        return [_doc_to_expense_list(doc) for doc in docs]
    except Exception as e:
        logger.error("Error getting expenses: %s", e)
        raise HTTPException(status_code=500, detail="Failed to fetch expenses")


@router.get("/total")
def total_expense(current_user=Depends(get_current_user_dependency)):
    """Get total of all expenses for the authenticated user."""
    try:
        db = get_db()
        pipeline = [
            {"$match": {"user_id": current_user.user_id}},
            {"$group": {"_id": None, "total": {"$sum": "$amount"}}},
        ]
        result = list(db["expenses"].aggregate(pipeline))
        total = float(result[0]["total"]) if result else 0.0
        return {"total_expense": total}
    except Exception as e:
        logger.error("Error getting total expense: %s", e)
        raise HTTPException(status_code=500, detail="Failed to calculate total expense")


@router.get("/category-summary")
def category_summary(current_user=Depends(get_current_user_dependency)):
    """Get summary of expenses by category for the authenticated user."""
    try:
        db = get_db()
        pipeline = [
            {"$match": {"user_id": current_user.user_id}},
            {"$group": {"_id": "$category", "total": {"$sum": "$amount"}}},
            {"$sort": {"total": -1}},
        ]
        rows = list(db["expenses"].aggregate(pipeline))
        return [[row["_id"], float(row["total"])] for row in rows]
    except Exception as e:
        logger.error("Error getting category summary: %s", e)
        raise HTTPException(status_code=500, detail="Failed to get category summary")


@router.get("/recent/{limit}")
def recent_expenses(limit: int = 10, current_user=Depends(get_current_user_dependency)):
    """Get recent expenses with limit for the authenticated user."""
    try:
        safe_limit = max(1, min(limit, 100))
        db = get_db()
        docs = (
            db["expenses"]
            .find({"user_id": current_user.user_id})
            .sort([("date", -1), ("id", -1)])
            .limit(safe_limit)
        )
        return [
            [int(d["id"]), d["date"], d["category"], float(d["amount"]), d.get("description") or ""]
            for d in docs
        ]
    except Exception as e:
        logger.error("Error getting recent expenses: %s", e)
        raise HTTPException(status_code=500, detail="Failed to get recent expenses")


@router.delete("/delete/{expense_id}")
def delete_expense(expense_id: int, current_user=Depends(get_current_user_dependency)):
    """Delete an expense by ID for the authenticated user."""
    try:
        db = get_db()
        res = db["expenses"].delete_one({"user_id": current_user.user_id, "id": expense_id})

        if res.deleted_count == 0:
            raise HTTPException(status_code=404, detail=f"Expense with ID {expense_id} not found")

        logger.info("Deleted expense ID: %s for user %s", expense_id, current_user.user_id)
        return {"status": "success", "message": f"Expense {expense_id} deleted"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error deleting expense: %s", e)
        raise HTTPException(status_code=500, detail="Failed to delete expense")


@router.post("/natural-language-search")
def natural_language_search(
    query: NaturalLanguageQuery,
    current_user=Depends(get_current_user_dependency),
):
    """Search expenses using natural language."""
    try:
        filters = parse_natural_language_query(query.query)
        db = get_db()

        mongo_filter: dict = {"user_id": current_user.user_id}

        if filters["category"]:
            mongo_filter["category"] = filters["category"]

        amount_filter = {}
        if filters["min_amount"] is not None:
            amount_filter["$gte"] = float(filters["min_amount"])
        if filters["max_amount"] is not None:
            amount_filter["$lte"] = float(filters["max_amount"])
        if amount_filter:
            mongo_filter["amount"] = amount_filter

        if filters["time_period"]:
            today = datetime.now()
            if filters["time_period"] == "today":
                mongo_filter["date"] = today.strftime("%Y-%m-%d")
            elif filters["time_period"] == "yesterday":
                yesterday = today - timedelta(days=1)
                mongo_filter["date"] = yesterday.strftime("%Y-%m-%d")
            elif filters["time_period"] == "week":
                week_ago = today - timedelta(days=7)
                mongo_filter["date"] = {"$gte": week_ago.strftime("%Y-%m-%d")}
            elif filters["time_period"] == "month":
                month_ago = today - timedelta(days=30)
                mongo_filter["date"] = {"$gte": month_ago.strftime("%Y-%m-%d")}
            elif filters["time_period"] == "year":
                year_ago = today - timedelta(days=365)
                mongo_filter["date"] = {"$gte": year_ago.strftime("%Y-%m-%d")}

        if filters["description_keywords"]:
            mongo_filter["$and"] = [
                {"description": {"$regex": re.escape(kw), "$options": "i"}}
                for kw in filters["description_keywords"]
            ]

        docs = db["expenses"].find(mongo_filter).sort([("date", -1), ("id", -1)])
        results = [
            [int(d["id"]), d["date"], d["category"], float(d["amount"]), d.get("description") or ""]
            for d in docs
        ]

        return {
            "query": query.query,
            "filters": filters,
            "results": results,
            "count": len(results),
        }
    except Exception as e:
        logger.error("Error in natural language search: %s", e)
        return {
            "query": query.query,
            "filters": {},
            "results": [],
            "count": 0,
        }


@router.put("/update/{expense_id}")
def update_expense(
    expense_id: int,
    exp: Expense,
    current_user=Depends(get_current_user_dependency),
):
    """Update an existing expense for the authenticated user."""
    try:
        db = get_db()
        res = db["expenses"].update_one(
            {"user_id": current_user.user_id, "id": expense_id},
            {
                "$set": {
                    "date": exp.date,
                    "category": exp.category,
                    "amount": float(exp.amount),
                    "description": exp.description,
                    "is_recurring": bool(exp.is_recurring),
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )

        if res.matched_count == 0:
            raise HTTPException(status_code=404, detail=f"Expense with ID {expense_id} not found")

        logger.info("Updated expense ID %s for user %s: %s - ₹%s", expense_id, current_user.user_id, exp.category, exp.amount)
        return {"status": "success", "message": "Expense updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error updating expense: %s", e)
        raise HTTPException(status_code=500, detail="Failed to update expense")
