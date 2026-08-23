"""Tests for /profile date filter — Step 6.

These tests verify the date-range filter functionality on the profile page.
"""

from datetime import datetime, timedelta


# -- Helpers ------------------------------------------------------------------


def _register(client, name, email, password="supersecret"):
    """Register a user via the public /register route."""
    return client.post(
        "/register",
        data={"name": name, "email": email, "password": password},
    )


def _login(client, email, password="supersecret"):
    """Log in a user. Does not follow redirect."""
    return client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


def _register_and_login(client, name, email, password="supersecret"):
    """Register + log in a user. Session is now active."""
    _register(client, name, email, password)
    _login(client, email, password)


def _add_expense(client, date, amount, description="Test expense", category="Food"):
    """Add an expense directly via DB (bypasses the stub /expenses/add route)."""
    import database.db as db_module
    conn = db_module.get_db()
    # Get user_id from the most recently created user (the one we just registered)
    row = conn.execute("SELECT id FROM users ORDER BY id DESC LIMIT 1").fetchone()
    if row is None:
        conn.close()
        return
    user_id = row["id"]
    conn.execute(
        "INSERT INTO expenses (user_id, date, amount, description, category) VALUES (?, ?, ?, ?, ?)",
        (user_id, date, amount, description, category),
    )
    conn.commit()
    conn.close()


# -- Auth guard ---------------------------------------------------------------


def test_profile_redirects_to_login_when_logged_out(client):
    """Unauthenticated GET /profile → 302 to /login."""
    resp = client.get("/profile", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.location


# -- All Time (default, no filter) -------------------------------------------


def test_profile_with_no_params_shows_all_expenses(client):
    """GET /profile with no query params returns all expenses (unfiltered)."""
    _register_and_login(client, name="Filter User", email="filter@example.com")
    _add_expense(client, "2025-01-15", 100.00, "January expense")
    _add_expense(client, "2025-06-20", 200.00, "June expense")

    resp = client.get("/profile")
    assert resp.status_code == 200
    # Both expenses should appear in the unfiltered view
    assert b"January expense" in resp.data
    assert b"June expense" in resp.data


# -- Preset filters -----------------------------------------------------------


def test_profile_thismonth_filter(client):
    """GET /profile?date_from=...&date_to=... with this month shows only this month's expenses."""
    _register_and_login(client, name="Month User", email="month@example.com")

    # Add expenses in different months
    today = datetime.now()
    first_day_of_month = today.replace(day=1).strftime("%Y-%m-%d")
    last_month = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m-%d")

    _add_expense(client, first_day_of_month, 50.00, "This month expense")
    _add_expense(client, last_month, 150.00, "Last month expense")

    resp = client.get(f"/profile?date_from={first_day_of_month}&date_to={today.strftime('%Y-%m-%d')}")
    assert resp.status_code == 200
    assert b"This month expense" in resp.data
    # Last month expense should NOT appear
    assert b"Last month expense" not in resp.data


def test_profile_last3months_filter(client):
    """Last 3 months filter excludes older expenses."""
    _register_and_login(client, name="3Month User", email="3month@example.com")

    today = datetime.now()
    three_months_ago = (today - timedelta(days=91)).strftime("%Y-%m-%d")

    _add_expense(client, today.strftime("%Y-%m-%d"), 75.00, "Recent expense")
    _add_expense(client, three_months_ago, 175.00, "Old expense")

    resp = client.get(f"/profile?date_from={(today - timedelta(days=90)).strftime('%Y-%m-%d')}&date_to={today.strftime('%Y-%m-%d')}")
    assert resp.status_code == 200
    assert b"Recent expense" in resp.data
    # Expense from 91 days ago should NOT appear (outside the 90-day window)
    assert b"Old expense" not in resp.data


def test_profile_alltime_preset_removes_filter(client):
    """All Time preset (no query params) shows all expenses."""
    _register_and_login(client, name="AllTime User", email="alltime@example.com")

    _add_expense(client, "2024-01-01", 10.00, "Old expense")
    _add_expense(client, "2025-08-01", 20.00, "New expense")

    # Request with no date params (All Time)
    resp = client.get("/profile")
    assert resp.status_code == 200
    assert b"Old expense" in resp.data
    assert b"New expense" in resp.data


# -- Custom date range --------------------------------------------------------


def test_profile_custom_date_range(client):
    """Custom date range shows only expenses within that range."""
    _register_and_login(client, name="Custom User", email="custom@example.com")

    _add_expense(client, "2025-03-15", 30.00, "March expense")
    _add_expense(client, "2025-05-15", 40.00, "May expense")
    _add_expense(client, "2025-07-15", 50.00, "July expense")

    # Filter to March-May only
    resp = client.get("/profile?date_from=2025-03-01&date_to=2025-05-31")
    assert resp.status_code == 200
    assert b"March expense" in resp.data
    assert b"May expense" in resp.data
    assert b"July expense" not in resp.data


# -- Validation: date_from > date_to ------------------------------------------


def test_profile_invalid_range_shows_error(client):
    """When date_from > date_to, flash error appears and falls back to unfiltered."""
    _register_and_login(client, name="Invalid User", email="invalid@example.com")

    _add_expense(client, "2025-01-15", 25.00, "January expense")
    _add_expense(client, "2025-06-20", 35.00, "June expense")

    # date_from is after date_to - should show error
    resp = client.get("/profile?date_from=2025-06-01&date_to=2025-01-01", follow_redirects=True)
    assert resp.status_code == 200
    # Error message should be displayed
    assert b"Start date must be before end date" in resp.data
    # Should fall back to showing all expenses
    assert b"January expense" in resp.data
    assert b"June expense" in resp.data


# -- Validation: malformed date strings ---------------------------------------


def test_profile_malformed_date_falls_back_to_unfiltered(client):
    """Malformed date string (e.g. date_from=not-a-date) falls back to unfiltered."""
    _register_and_login(client, name="Malformed User", email="malformed@example.com")

    _add_expense(client, "2025-04-10", 45.00, "April expense")

    # Malformed date should not crash - should fall back to all
    resp = client.get("/profile?date_from=not-a-date&date_to=2025-12-31")
    assert resp.status_code == 200
    # Should show the expense (unfiltered)
    assert b"April expense" in resp.data


# -- Summary stats respect filter ---------------------------------------------


def test_profile_summary_stats_update_with_filter(client):
    """Summary stats (total, count, top category) update based on date filter."""
    _register_and_login(client, name="Stats User", email="stats@example.com")

    # Add expenses in different months
    today = datetime.now()
    first_day_of_month = today.replace(day=1).strftime("%Y-%m-%d")

    _add_expense(client, first_day_of_month, 100.00, "This month food", "Food")
    _add_expense(client, "2024-01-15", 500.00, "Old entertainment", "Entertainment")

    # Get all expenses
    resp_all = client.get("/profile")
    assert b"600" in resp_all.data  # Total: 100 + 500

    # Filter to this month only
    resp_month = client.get(f"/profile?date_from={first_day_of_month}&date_to={today.strftime('%Y-%m-%d')}")
    assert resp_month.status_code == 200
    # Should show only this month's total
    assert b"100" in resp_month.data
    assert b"Food" in resp_month.data  # Top category should be Food


# -- Category breakdown respects filter ---------------------------------------


def test_profile_category_breakdown_updates_with_filter(client):
    """Category breakdown percentages recalculate based on filtered data."""
    _register_and_login(client, name="Breakdown User", email="breakdown@example.com")

    today = datetime.now()
    first_day_of_month = today.replace(day=1).strftime("%Y-%m-%d")

    _add_expense(client, first_day_of_month, 80.00, "Food expense", "Food")
    _add_expense(client, first_day_of_month, 20.00, "Transport expense", "Transport")
    _add_expense(client, "2023-12-01", 1000.00, "Old shopping", "Shopping")

    # All time - breakdown should include all categories
    resp_all = client.get("/profile")
    assert resp_all.status_code == 200

    # This month only - should show Food (80%) and Transport (20%)
    resp_month = client.get(f"/profile?date_from={first_day_of_month}&date_to={today.strftime('%Y-%m-%d')}")
    assert resp_month.status_code == 200
    # Shopping should NOT appear in this month's breakdown
    assert b"Shopping" not in resp_month.data


# -- Rupee symbol always displayed --------------------------------------------


def test_profile_rupee_symbol_displayed_regardless_of_filter(client):
    """Rupee symbol displays regardless of the active filter."""
    _register_and_login(client, name="Rupee User", email="rupee@example.com")

    _add_expense(client, "2025-02-01", 123.45, "Test expense")

    # Without filter
    resp_all = client.get("/profile")
    assert "₹" in resp_all.data.decode("utf-8")

    # With filter
    today = datetime.now().strftime("%Y-%m-%d")
    resp_filter = client.get(f"/profile?date_from=2025-01-01&date_to={today}")
    assert "₹" in resp_filter.data.decode("utf-8")


# -- Empty state in filtered range --------------------------------------------


def test_profile_empty_state_when_no_expenses_in_range(client):
    """User with no expenses in selected range sees 0.00, 0 transactions."""
    _register_and_login(client, name="Empty User", email="empty@example.com")

    # Add expense from 2020 (outside any recent range)
    _add_expense(client, "2020-01-01", 999.00, "Very old expense")

    # Filter to this month - should show empty state
    today = datetime.now()
    first_day = today.replace(day=1).strftime("%Y-%m-%d")
    resp = client.get(f"/profile?date_from={first_day}&date_to={today.strftime('%Y-%m-%d')}")

    assert resp.status_code == 200
    # Should show zero amounts
    assert b"0.00" in resp.data
    assert b"0" in resp.data


# -- Active filter indication -------------------------------------------------


def test_profile_shows_active_filter_state(client):
    """The active preset or custom range is visually indicated in the template."""
    _register_and_login(client, name="Active User", email="active@example.com")

    today = datetime.now()
    first_day = today.replace(day=1).strftime("%Y-%m-%d")

    # Request with This Month filter
    resp = client.get(f"/profile?date_from={first_day}&date_to={today.strftime('%Y-%m-%d')}")
    assert resp.status_code == 200

    # The filter bar should be present
    assert b'filter-bar' in resp.data or b'filter-pill' in resp.data

    # Custom range should be reflected in the input values
    assert first_day.encode() in resp.data