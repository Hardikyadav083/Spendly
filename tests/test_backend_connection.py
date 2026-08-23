"""Tests for backend connection — Step 5.

Unit tests for database/queries.py helpers and route tests for GET /profile
with live DB data. Organised by data concern:
  §1: User info (get_user_by_id)
  §2: Transaction history (get_recent_transactions)
  §3: Summary stats (get_summary_stats)
  §4: Category breakdown (get_category_breakdown)
  §5: Route tests — /profile with seed data
"""

import sqlite3

import pytest

from database.db import get_db
from database.queries import (
    get_category_breakdown,
    get_recent_transactions,
    get_summary_stats,
    get_user_by_id,
)


# -- Helpers ------------------------------------------------------------------


def _get_seed_user_id():
    """Return the id of the demo seed user."""
    conn = get_db()
    row = conn.execute(
        "SELECT id FROM users WHERE email = ?", ("demo@spendly.com",)
    ).fetchone()
    conn.close()
    return row["id"] if row else None


def _login_seed_user(client):
    """Log in with the seed user credentials (demo@spendly.com / demo123)."""
    client.post(
        "/login",
        data={"email": "demo@spendly.com", "password": "demo123"},
        follow_redirects=False,
    )


def _register_and_login(client, name, email, password="supersecret"):
    """Register + log in a brand-new user (no expenses)."""
    client.post(
        "/register",
        data={"name": name, "email": email, "password": password},
    )
    client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


# ============================================================================ #
# §1  USER INFO — get_user_by_id                                               #
# ============================================================================ #
def test_get_user_by_id_valid(app):
    """Valid seed user returns dict with name, email, member_since."""
    uid = _get_seed_user_id()
    result = get_user_by_id(uid)
    assert result is not None
    assert result["name"] == "Demo User"
    assert result["email"] == "demo@spendly.com"
    assert "member_since" in result
    # member_since is "Month YYYY" format
    parts = result["member_since"].split()
    assert len(parts) == 2
    assert parts[1].isdigit()


def test_get_user_by_id_nonexistent(app):
    """Non-existent user_id returns None."""
    result = get_user_by_id(999999)
    assert result is None


# ============================================================================ #
# §2  TRANSACTION HISTORY — get_recent_transactions                            #
# ============================================================================ #


def test_get_recent_transactions_with_expenses(app):
    """Seed user gets 8 transactions, newest-first, each with required keys."""
    uid = _get_seed_user_id()
    result = get_recent_transactions(uid)
    assert len(result) == 8
    # Each item has the required keys
    for tx in result:
        assert "date" in tx
        assert "description" in tx
        assert "category" in tx
        assert "amount" in tx
        assert "slug" in tx
    # Newest first — first item should be Aug 18 (Dinner out)
    assert result[0]["description"] == "Dinner out"


def test_get_recent_transactions_no_expenses(app):
    """User with no expenses gets empty list."""
    # Register a fresh user directly in DB
    conn = get_db()
    from werkzeug.security import generate_password_hash
    conn.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        ("Empty User", "empty_tx@test.com", generate_password_hash("password123")),
    )
    conn.commit()
    row = conn.execute("SELECT id FROM users WHERE email = ?", ("empty_tx@test.com",)).fetchone()
    uid = row["id"]
    conn.close()
    result = get_recent_transactions(uid)
    assert result == []


def test_get_recent_transactions_respects_limit(app):
    """Limit parameter caps the number of returned transactions."""
    uid = _get_seed_user_id()
    result = get_recent_transactions(uid, limit=3)
    assert len(result) == 3


# ============================================================================ #
# §3  SUMMARY STATS — get_summary_stats                                       #
# ============================================================================ #
def test_get_summary_stats_with_expenses(app):
    """Seed user: total_spent=5,268.50, transaction_count=8, top_category=Bills."""
    uid = _get_seed_user_id()
    result = get_summary_stats(uid)
    assert result["total_spent"] == "5,268.50"
    assert result["transaction_count"] == 8
    assert result["top_category"] == "Bills"


def test_get_summary_stats_no_expenses(app):
    """User with no expenses gets zeros and dash."""
    conn = get_db()
    from werkzeug.security import generate_password_hash
    conn.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        ("Empty Stats User", "empty_stats@test.com", generate_password_hash("password123")),
    )
    conn.commit()
    row = conn.execute("SELECT id FROM users WHERE email = ?", ("empty_stats@test.com",)).fetchone()
    uid = row["id"]
    conn.close()
    result = get_summary_stats(uid)
    assert result["total_spent"] == "0.00"
    assert result["transaction_count"] == 0
    assert result["top_category"] == "—"


# ============================================================================ #
# §4  CATEGORY BREAKDOWN — get_category_breakdown                              #
# ============================================================================ #
def test_get_category_breakdown_with_expenses(app):
    """Seed user gets breakdown ordered by amount desc; pct sums to 100."""
    uid = _get_seed_user_id()
    result = get_category_breakdown(uid)
    # Seed data has 7 categories (Food appears twice: 250 + 350 = 600)
    assert len(result) == 7
    # Ordered by amount descending — Bills (1800) should be first
    assert result[0]["name"] == "Bills"
    # Each item has required keys
    for cat in result:
        assert "name" in cat
        assert "amount" in cat
        assert "pct" in cat
        assert "slug" in cat
    # pct values are integers summing to 100
    total_pct = sum(cat["pct"] for cat in result)
    assert total_pct == 100


def test_get_category_breakdown_no_expenses(app):
    """User with no expenses gets empty list."""
    conn = get_db()
    from werkzeug.security import generate_password_hash
    conn.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        ("Empty Cat User", "empty_cat@test.com", generate_password_hash("password123")),
    )
    conn.commit()
    row = conn.execute("SELECT id FROM users WHERE email = ?", ("empty_cat@test.com",)).fetchone()
    uid = row["id"]
    conn.close()
    result = get_category_breakdown(uid)
    assert result == []


def test_get_category_breakdown_pct_integers(app):
    """All pct values are integers."""
    uid = _get_seed_user_id()
    result = get_category_breakdown(uid)
    for cat in result:
        assert isinstance(cat["pct"], int)


# ============================================================================ #
# §5  ROUTE TESTS — GET /profile                                               #
# ============================================================================ #


def test_profile_unauthenticated_redirects(client):
    """GET /profile without login → 302 to /login."""
    resp = client.get("/profile", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.location


def test_profile_seed_user_returns_200(client):
    """Seed user GET /profile → 200."""
    _login_seed_user(client)
    resp = client.get("/profile")
    assert resp.status_code == 200


def test_profile_shows_transaction_rows_for_seed_user(client):
    """Seed user profile shows transaction descriptions from seed data."""
    _login_seed_user(client)
    resp = client.get("/profile")
    body = resp.data.decode("utf-8")
    assert "Dinner out" in body
    assert "Electricity bill" in body
    assert "Groceries" in body


def test_profile_transactions_newest_first(client):
    """Transaction table rows appear newest-first (Aug 18 before Aug 01)."""
    _login_seed_user(client)
    resp = client.get("/profile")
    body = resp.data.decode("utf-8")
    pos_dinner = body.index("Dinner out")
    pos_groceries = body.index("Groceries")
    assert pos_dinner < pos_groceries, "Newest transaction should appear first"


def test_profile_transactions_show_rupee_symbol(client):
    """All transaction amounts display ₹ symbol."""
    _login_seed_user(client)
    resp = client.get("/profile")
    body = resp.data.decode("utf-8")
    assert "₹1,800.00" in body
    assert "₹" in body


def test_profile_shows_total_spent_for_seed_user(client):
    """Seed user profile shows ₹5,268.50 total spent."""
    _login_seed_user(client)
    resp = client.get("/profile")
    body = resp.data.decode("utf-8")
    assert "5,268.50" in body


def test_profile_shows_transaction_count_for_seed_user(client):
    """Seed user shows 8 transactions."""
    _login_seed_user(client)
    resp = client.get("/profile")
    body = resp.data.decode("utf-8")
    assert ">8<" in body or ">8 " in body or "8</span>" in body


def test_profile_shows_top_category_for_seed_user(client):
    """Seed user top category is Bills."""
    _login_seed_user(client)
    resp = client.get("/profile")
    body = resp.data.decode("utf-8")
    assert "Bills" in body


def test_profile_shows_rupee_on_total_spent(client):
    """Total spent displays with ₹ symbol."""
    _login_seed_user(client)
    resp = client.get("/profile")
    body = resp.data.decode("utf-8")
    assert "₹5,268.50" in body


def test_profile_empty_user_shows_zero_stats(client):
    """Brand-new user with no expenses sees zero stats, no errors."""
    _register_and_login(client, name="Zero User", email="zero@test.com")
    resp = client.get("/profile")
    assert resp.status_code == 200
    body = resp.data.decode("utf-8")
    assert "0.00" in body


def test_profile_shows_category_bars_for_seed_user(client):
    """Seed user profile renders category bar CSS classes."""
    _login_seed_user(client)
    resp = client.get("/profile")
    body = resp.data.decode("utf-8")
    assert "profile-bar-bills" in body
    assert "profile-bar-food" in body
    assert "profile-bar-shopping" in body


def test_profile_shows_all_seven_categories_for_seed_user(client):
    """Seed user has expenses in all 7 categories."""
    _login_seed_user(client)
    resp = client.get("/profile")
    body = resp.data.decode("utf-8")
    for cat_name in ["Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other"]:
        assert cat_name in body, f"Category '{cat_name}' not found in profile"


def test_profile_category_amounts_show_rupee(client):
    """Category amounts display ₹ symbol."""
    _login_seed_user(client)
    resp = client.get("/profile")
    body = resp.data.decode("utf-8")
    assert "₹1,800.00" in body  # Bills amount
