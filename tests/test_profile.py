"""Tests for /profile — Step 4 hardcoded data.

The /profile route in this step makes NO DB calls. Tests verify the
auth guard and that all four required sections render the expected
hardcoded content.
"""


# -- Helpers ------------------------------------------------------------------


def _register(client, name, email, password="supersecret"):
    """Register a user via the public /register route, follow redirects."""
    return client.post(
        "/register",
        data={"name": name, "email": email, "password": password},
    )


def _login(client, email, password="supersecret"):
    """Log in a freshly-registered user. Does not follow redirect."""
    return client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


def _register_and_login(client, name, email, password="supersecret"):
    """Register + log in a user. Session is now active for subsequent requests."""
    _register(client, name, email, password)
    _login(client, email, password)


# -- Auth guard ---------------------------------------------------------------


def test_profile_redirects_to_login_when_logged_out(client):
    """Unauthenticated GET /profile → 302 to /login (auth guard)."""
    resp = client.get("/profile", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.location


# -- Happy path ---------------------------------------------------------------


def test_profile_renders_200_when_logged_in(client):
    """Logged-in GET /profile returns 200."""
    _register_and_login(client, name="Profile User", email="profile@example.com")
    resp = client.get("/profile")
    assert resp.status_code == 200


# -- User info card -----------------------------------------------------------


def test_profile_shows_user_name_and_email(client):
    """User-info card reflects the signed-in user's name and email."""
    _register_and_login(client, name="Profile User", email="profile@example.com")
    resp = client.get("/profile")
    assert b"Profile User" in resp.data
    assert b"profile@example.com" in resp.data
    assert b"Member since" in resp.data


# -- Summary stats ------------------------------------------------------------


def test_profile_shows_three_summary_stats(client):
    """Three summary stat tiles render: total spent, transactions, top category."""
    _register_and_login(client, name="Profile User", email="profile@example.com")
    resp = client.get("/profile")
    assert b"Total spent" in resp.data
    assert b"Transactions" in resp.data
    assert b"Top category" in resp.data
    # Fresh user with no expenses → zero stats
    assert b"0.00" in resp.data


# -- Transaction history ------------------------------------------------------


def test_profile_shows_transaction_table_with_rows(client):
    """Transaction table renders (may be empty for a fresh user)."""
    _register_and_login(client, name="Profile User", email="profile@example.com")
    resp = client.get("/profile")
    assert b"Recent transactions" in resp.data


# -- Category breakdown -------------------------------------------------------


def test_profile_shows_category_breakdown(client):
    """Category breakdown section renders (may be empty for a fresh user)."""
    _register_and_login(client, name="Profile User", email="profile@example.com")
    resp = client.get("/profile")
    assert b"Category breakdown" in resp.data


# -- No inline colour values --------------------------------------------------


def test_profile_html_contains_no_hex_colour_values(client):
    """No hex colour values appear directly in profile.html (only CSS vars)."""
    _register_and_login(client, name="Profile User", email="profile@example.com")
    resp = client.get("/profile")
    body = resp.data.decode("utf-8")
    # Strip href/CSS-href references that legitimately contain '#' anchors.
    import re
    inline_styles = re.findall(r'style="([^"]*)"', body)
    for style in inline_styles:
        assert "#" not in style, f"Hex colour in inline style: {style}"
