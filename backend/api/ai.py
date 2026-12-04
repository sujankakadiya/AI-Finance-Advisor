# backend/api/ai.py
import logging
import os

import requests
from fastapi import APIRouter, Depends

from backend.api.auth import get_current_user_dependency
from backend.database import get_db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ai", tags=["ai"])


def get_ai_suggestions(expenses):
    """Generate AI suggestions via Groq Cloud API with mock fallback."""
    if not expenses:
        return "No expenses found. Please add some expenses to get saving tips."

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return "❌ Please set GROQ_API_KEY in your environment configuration"

    expense_list = []
    total = 0.0
    category_totals = {}

    for e in expenses:
        date = e[1]
        category = e[2]
        amount = float(e[3])
        description = e[4]

        expense_list.append(f"• {date}: {category} - ₹{amount:.2f} ({description})")
        total += amount
        category_totals[category] = category_totals.get(category, 0.0) + amount

    expense_text = "\n".join(expense_list[:10])

    try:
        prompt = f"""You are a personal finance expert. Analyze these expenses and provide:
        saving tips, and suggest where I can save money based on importance.
        
        Explain in short bullet point manner, no big points. in 5-7 points only.
        Don't provide general saving suggestions, provide suggestions from data like
        if travel is with highest expense you should reply to that context.
        
    ---
    EXPENSE DATA:
    Total: ₹{total:.2f}
    Category Breakdown: {', '.join([f'{k}: ₹{v:.2f}' for k, v in category_totals.items()])}

    Recent Transactions:
    {expense_text}
    ---
    Provide specific, actionable advice. Keep response under 150 words, practical, and friendly."""

        logger.info("Calling Groq API with Llama 3.1...")

        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": "llama-3.1-8b-instant",
                "messages": [
                    {"role": "system", "content": "You are a helpful personal finance advisor."},
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": 500,
                "temperature": 0.7,
            },
            timeout=30,
        )

        if response.status_code == 200:
            result = response.json()
            choices = result.get("choices") or []
            if choices and "message" in choices[0] and "content" in choices[0]["message"]:
                ai_text = choices[0]["message"]["content"]
                from backend.utils import calculate_spending_score

                spending_score = calculate_spending_score(expenses)
                return (
                    f"🤖 **AI Financial Advisor**:\n\n{ai_text}\n\n"
                    f"📊 **Financial Health Score: {spending_score}/100**"
                )

            logger.error("Groq API returned unexpected payload structure")
            return get_mock_ai_suggestions(expenses, total, category_totals)
        else:
            logger.error("Groq API Error %s", response.status_code)
            return get_mock_ai_suggestions(expenses, total, category_totals)

    except Exception as e:
        logger.error("Groq API Exception (%s)", e.__class__.__name__)
        return get_mock_ai_suggestions(expenses, total, category_totals)


def get_mock_ai_suggestions(expenses, total, category_totals):
    """Fallback mock AI suggestions."""
    if not expenses:
        return "No expenses found."

    from backend.utils import calculate_spending_score

    spending_score = calculate_spending_score(expenses)
    highest_cat = max(category_totals.items(), key=lambda x: x[1]) if category_totals else ("None", 0)

    mock_response = f"""🤖 **AI Financial Advisor**:

📊 **Financial Health Score: {spending_score}/100**

## SPENDING ANALYSIS
Total: ₹{total:.2f} across {len(expenses)} transactions.
Highest category: '{highest_cat[0]}' at ₹{highest_cat[1]:.2f}

## TOP RECOMMENDATIONS
1. **Review {highest_cat[0]} Expenses**: Optimize ₹{highest_cat[1]:.2f} spending
2. **Weekly Expense Tracking**: Review spending every Sunday
3. **30-Day Rule**: Wait 30 days for non-essential purchases over ₹500
4. **Automate Savings**: Set up automatic transfers
5. **Use Budget Planning**: Set category budgets in the app

## NEXT STEPS
• Set up budgets for top 3 categories
• Create a savings goal"""

    return mock_response


@router.get("/suggestions")
def ai_suggestions(current_user=Depends(get_current_user_dependency)):
    """Get AI-generated saving suggestions for the authenticated user."""
    try:
        db = get_db()
        docs = (
            db["expenses"]
            .find({"user_id": current_user.user_id})
            .sort([("date", -1), ("id", -1)])
            .limit(50)
        )
        expenses = [
            [
                int(d["id"]),
                d["date"],
                d["category"],
                float(d["amount"]),
                d.get("description") or "",
            ]
            for d in docs
        ]
        logger.info("Generating suggestions for %d expenses", len(expenses))
        advice = get_ai_suggestions(expenses)
        return {"ai_suggestions": advice}
    except Exception as e:
        logger.error("Error getting AI suggestions: %s", e)
        return {"ai_suggestions": "Error generating suggestions. Please try again."}
