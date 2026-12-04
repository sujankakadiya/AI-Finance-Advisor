"""
Comprehensive MongoDB Atlas migration test suite for AI Finance Advisor.
Covers database connectivity/indexes, auth, user isolation, expenses, budgets,
savings goals, dashboard, analytics, achievements, and Groq AI + fallback.
"""

import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.database import close_db, get_db, init_db, test_connection as check_db_connection
from backend.main import app


def _cleanup_test_users(user_ids):
    if not user_ids:
        return
    db = get_db()
    for coll in (
        "users",
        "user_sessions",
        "expenses",
        "budgets",
        "savings_goals",
        "achievements",
        "spending_patterns",
    ):
        db[coll].delete_many({"user_id": {"$in": list(user_ids)}})
    db["counters"].delete_many(
        {"_id": {"$regex": "^(" + "|".join(user_ids) + "):"}}
    )


@pytest.fixture(scope="module")
def client_and_cleanup():
    created_user_ids = set()
    with TestClient(app) as client:
        yield client, created_user_ids
    # Re-ensure connection to clean up temporary test records
    init_db()
    _cleanup_test_users(created_user_ids)
    close_db()


def test_database_connection_and_indexes(client_and_cleanup):
    assert check_db_connection() is True
    db = get_db()

    expected_collections = {
        "users",
        "user_sessions",
        "expenses",
        "budgets",
        "savings_goals",
        "achievements",
        "spending_patterns",
    }
    # Verify indexes exist on all 7 required collections
    assert "idx_users_email_unique" in db["users"].index_information()
    assert "idx_users_user_id_unique" in db["users"].index_information()
    assert "idx_sessions_session_id_unique" in db["user_sessions"].index_information()
    assert "idx_sessions_expires_ttl" in db["user_sessions"].index_information()
    assert "idx_expenses_user_id_id_unique" in db["expenses"].index_information()
    assert "idx_budgets_user_id_category_unique" in db["budgets"].index_information()
    assert "idx_goals_user_id_id_unique" in db["savings_goals"].index_information()
    assert "idx_achievements_user_id_badge_unique" in db["achievements"].index_information()
    assert "idx_patterns_user_id_detected_at" in db["spending_patterns"].index_information()
    assert len(expected_collections) == 7


def test_health_endpoint(client_and_cleanup):
    client, _ = client_and_cleanup
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "healthy"
    assert body["database"] == "MongoDB Atlas"
    assert body["db_connected"] is True
    assert body["ai_provider"] == "Groq (Llama 3.1)"


def test_connection_failure_handling_safe():
    """Verify connection failure returns False safely without exposing secrets."""
    with patch("backend.database.get_client", side_effect=RuntimeError("simulated connection failure")):
        assert check_db_connection() is False


def test_auth_signup_login_logout_and_isolation(client_and_cleanup):
    client, created_user_ids = client_and_cleanup
    suffix = uuid.uuid4().hex[:8]
    email_a = f"test_a_{suffix}@example.com"
    email_b = f"test_b_{suffix}@example.com"
    password = "StrongPass@123"

    # Weak password rejected
    res = client.post("/auth/signup", json={"email": email_a, "password": "weak", "full_name": "Weak"})
    assert res.status_code == 400

    # Signup User A
    res_a = client.post("/auth/signup", json={"email": email_a, "password": password, "full_name": "User A"})
    assert res_a.status_code == 200
    data_a = res_a.json()
    created_user_ids.add(data_a["user_id"])
    assert data_a["token_type"] == "bearer"

    # Duplicate email rejected
    dup = client.post("/auth/signup", json={"email": email_a, "password": password, "full_name": "Dup"})
    assert dup.status_code == 400

    # Invalid password login rejected
    bad_login = client.post("/auth/login", json={"email": email_a, "password": "WrongPass@123"})
    assert bad_login.status_code == 401

    # Valid login User A
    login_a = client.post("/auth/login", json={"email": email_a, "password": password})
    assert login_a.status_code == 200
    token_a = login_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Unauthenticated /auth/me rejected
    assert client.get("/auth/me").status_code in (401, 403)

    # Authenticated /auth/me succeeds
    me_a = client.get("/auth/me", headers=headers_a)
    assert me_a.status_code == 200
    assert me_a.json()["email"] == email_a

    # Signup User B
    res_b = client.post("/auth/signup", json={"email": email_b, "password": password, "full_name": "User B"})
    assert res_b.status_code == 200
    data_b = res_b.json()
    created_user_ids.add(data_b["user_id"])
    headers_b = {"Authorization": f"Bearer {data_b['access_token']}"}

    # User A creates an expense, budget, and goal
    add_exp = client.post(
        "/expenses/add",
        headers=headers_a,
        json={"date": "2026-12-04", "category": "Food", "amount": 6000.0, "description": "Team lunch", "is_recurring": True},
    )
    assert add_exp.status_code == 200
    exp_id = add_exp.json()["id"]

    assert client.post("/budgets/set", headers=headers_a, json={"category": "Food", "monthly_budget": 10000}).status_code == 200
    goal_res = client.post(
        "/goals/add",
        headers=headers_a,
        json={"name": "Emergency", "target_amount": 30000, "current_amount": 3000, "deadline": None},
    )
    assert goal_res.status_code == 200
    goal_id = goal_res.json()["goal_id"]

    # User B MUST NOT see or modify User A's records
    assert client.get("/expenses/all", headers=headers_b).json() == []
    assert client.get("/expenses/total", headers=headers_b).json()["total_expense"] == 0.0
    assert client.put(
        f"/expenses/update/{exp_id}",
        headers=headers_b,
        json={"date": "2026-12-04", "category": "Food", "amount": 1, "description": "hack"},
    ).status_code == 404
    assert client.delete(f"/expenses/delete/{exp_id}", headers=headers_b).status_code == 404
    assert client.get("/budgets/all", headers=headers_b).json() == []
    assert client.delete("/budgets/delete/Food", headers=headers_b).status_code == 404
    assert client.get("/goals/all", headers=headers_b).json() == []
    assert client.delete(f"/goals/delete/{goal_id}", headers=headers_b).status_code == 404

    # Protected endpoints reject unauthenticated requests
    assert client.get("/expenses/total").status_code in (401, 403)
    assert client.get("/expenses/category-summary").status_code in (401, 403)
    assert client.get("/expenses/recent/5").status_code in (401, 403)

    # Session expiration handling
    db = get_db()
    login_b_again = client.post("/auth/login", json={"email": email_b, "password": password})
    token_b2 = login_b_again.json()["access_token"]
    db["user_sessions"].update_one(
        {"access_token": token_b2},
        {"$set": {"expires_at": datetime.now(timezone.utc) - timedelta(minutes=5)}},
    )
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token_b2}"}).status_code == 401

    # Logout revokes token_a
    assert client.post("/auth/logout", headers=headers_a).status_code == 200
    assert client.get("/auth/me", headers=headers_a).status_code == 401


def test_full_features_crud_analytics_achievements_and_ai(client_and_cleanup):
    client, created_user_ids = client_and_cleanup
    suffix = uuid.uuid4().hex[:8]
    email = f"test_full_{suffix}@example.com"
    password = "FullTest@123"

    signup = client.post("/auth/signup", json={"email": email, "password": password, "full_name": "Full Tester"})
    assert signup.status_code == 200
    created_user_ids.add(signup.json()["user_id"])
    headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}

    # Add 12 expenses across 5 categories & 4 months to trigger achievements, patterns, predictions
    sample_expenses = [
        ("2026-09-05", "Food", 450.0, "Lunch", False),
        ("2026-09-12", "Transport", 300.0, "Metro", True),
        ("2026-09-20", "Shopping", 1200.0, "Shoes", False),
        ("2026-10-03", "Food", 550.0, "Dinner", False),
        ("2026-10-14", "Bills", 2000.0, "Electricity", True),
        ("2026-10-22", "Entertainment", 600.0, "Movie", False),
        ("2026-11-04", "Healthcare", 5500.0, "Checkup", False),
        ("2026-11-11", "Food", 400.0, "Coffee", False),
        ("2026-11-19", "Transport", 350.0, "Cab", False),
        ("2026-12-01", "Food", 250.0, "Snacks", False),
        ("2026-12-02", "Shopping", 150.0, "Book", False),
        ("2026-12-03", "Bills", 1800.0, "Internet", True),
    ]
    added_ids = []
    for dt, cat, amt, desc, rec in sample_expenses:
        r = client.post(
            "/expenses/add",
            headers=headers,
            json={"date": dt, "category": cat, "amount": amt, "description": desc, "is_recurring": rec},
        )
        assert r.status_code == 200
        added_ids.append(r.json()["id"])

    # Verify expenses list, total, category-summary, recent, update, NL search, delete
    all_exp = client.get("/expenses/all", headers=headers).json()
    assert len(all_exp) == 12
    assert any(e[5] == 1 for e in all_exp)  # recurring preserved

    total_res = client.get("/expenses/total", headers=headers).json()
    assert total_res["total_expense"] == sum(x[2] for x in sample_expenses)

    cat_sum = client.get("/expenses/category-summary", headers=headers).json()
    assert len(cat_sum) == 6

    recent = client.get("/expenses/recent/5", headers=headers).json()
    assert len(recent) == 5

    # Update one expense
    target_id = added_ids[0]
    upd = client.put(
        f"/expenses/update/{target_id}",
        headers=headers,
        json={"date": "2026-09-05", "category": "Food", "amount": 500.0, "description": "Updated Lunch", "is_recurring": True},
    )
    assert upd.status_code == 200

    # Natural language search (filter parsing + description match)
    nl_filter = client.post("/expenses/natural-language-search", headers=headers, json={"query": "food over 400"})
    assert nl_filter.status_code == 200
    assert nl_filter.json()["filters"]["category"] == "Food"
    assert nl_filter.json()["filters"]["min_amount"] == 400.0

    nl_desc = client.post("/expenses/natural-language-search", headers=headers, json={"query": "Lunch"})
    assert nl_desc.status_code == 200
    assert nl_desc.json()["count"] >= 1

    # Delete one expense
    del_res = client.delete(f"/expenses/delete/{added_ids[-1]}", headers=headers)
    assert del_res.status_code == 200

    # Budgets CRUD
    assert client.post("/budgets/set", headers=headers, json={"category": "Food", "monthly_budget": 5000}).status_code == 200
    assert client.post("/budgets/set", headers=headers, json={"category": "Food", "monthly_budget": 6000}).status_code == 200
    budgets = client.get("/budgets/all", headers=headers).json()
    assert len(budgets) == 1 and budgets[0]["budget"] == 6000.0
    assert client.delete("/budgets/delete/Food", headers=headers).status_code == 200

    # Savings Goals CRUD (with and without deadline)
    g1 = client.post("/goals/add", headers=headers, json={"name": "Laptop", "target_amount": 60000, "current_amount": 0, "deadline": None}).json()
    tomorrow = (datetime.now() + timedelta(days=10)).strftime("%Y-%m-%d")
    g2 = client.post("/goals/add", headers=headers, json={"name": "Trip", "target_amount": 10000, "current_amount": 2000, "deadline": tomorrow}).json()
    goals = client.get("/goals/all", headers=headers).json()
    assert len(goals) == 2
    assert goals[0]["needed_per_day"] == 2000.0  # 60000 / 30 days default
    assert goals[1]["needed_per_day"] == 800.0   # 8000 / 10 days

    assert client.post(f"/goals/update/{g1['goal_id']}", headers=headers, json={"current_amount": 15000}).status_code == 200
    assert client.put(f"/goals/update-custom/{g1['goal_id']}", headers=headers, json={"current_amount": 20000}).status_code == 200
    stats = client.get("/goals/stats", headers=headers).json()
    assert stats["total_goals"] == 2
    assert client.delete(f"/goals/delete/{g1['goal_id']}", headers=headers).status_code == 200
    assert client.delete(f"/goals/delete/{g2['goal_id']}", headers=headers).status_code == 200

    # Dashboard & Analytics
    dash = client.get("/dashboard/stats", headers=headers).json()
    assert dash["category_count"] == 6
    assert dash["achievements_count"] >= 4

    heatmap = client.get("/analysis/heatmap?year=2026&month=12", headers=headers).json()
    assert heatmap["year"] == 2026 and heatmap["month"] == 12 and len(heatmap["heatmap"]) >= 4

    patterns = client.get("/analysis/patterns", headers=headers).json()
    assert isinstance(patterns, list)

    predictions = client.get("/analysis/predictions?months=3", headers=headers).json()
    assert len(predictions) == 3

    score = client.get("/analysis/score", headers=headers).json()
    assert 0 <= score["score"] <= 100

    # Achievements
    achs = client.get("/achievements/all", headers=headers).json()
    earned_names = {a["badge_name"] for a in achs["earned"]}
    assert {"first_expense", "big_spender", "category_explorer", "high_value"}.issubset(earned_names)

    # AI Assistant (live Groq call + mocked fallback verification)
    ai_live = client.get("/ai/suggestions", headers=headers)
    assert ai_live.status_code == 200
    assert "Financial Health Score" in ai_live.json()["ai_suggestions"]

    with patch("backend.api.ai.requests.post", side_effect=RuntimeError("Groq timeout")):
        ai_fallback = client.get("/ai/suggestions", headers=headers)
        assert ai_fallback.status_code == 200
        assert "TOP RECOMMENDATIONS" in ai_fallback.json()["ai_suggestions"]
