"""Tests for /login, /logout, /dashboard, and the session-aware navbar.

Depends on tests/conftest.py fixtures (app, client) which patch DB_PATH
to a tmp file. Each test starts with no session — client is function-scoped.
"""


# -- Helpers ------------------------------------------------------------------


def _register(client, name="Login Test", email="logintest@example.com", password="supersecret"):
    """Register a user via the public /register route, follow redirects."""
    return client.post(
        "/register",
        data={"name": name, "email": email, "password": password},
    )


# -- GET /login ---------------------------------------------------------------


def test_get_login_renders_form(client):
    """Regression: GET /login still renders the form unchanged."""
    resp = client.get("/login")
    assert resp.status_code == 200
    assert b"Welcome back" in resp.data
    assert b'name="email"' in resp.data
    assert b'name="password"' in resp.data
    assert b'action="/login"' in resp.data  # url_for output


# -- Login validation ---------------------------------------------------------


def test_post_login_empty_email_shows_error(client):
    """Both fields empty → 'Please enter your email and password.' message."""
    resp = client.post("/login", data={"email": "", "password": ""})
    assert resp.status_code == 200
    assert b"Please enter your email and password." in resp.data


def test_post_login_empty_password_shows_error(client):
    """Email present, password empty → empty-fields message."""
    resp = client.post("/login", data={"email": "x@y.com", "password": ""})
    assert b"Please enter your email and password." in resp.data


def test_post_login_unknown_email_shows_generic_error(client):
    """Email not in DB → generic 'Invalid email or password.' message."""
    resp = client.post(
        "/login",
        data={"email": "nobody@example.com", "password": "whatever123"},
    )
    assert resp.status_code == 200
    assert b"Invalid email or password." in resp.data


# -- Login happy path ---------------------------------------------------------


def test_post_login_valid_credentials_redirects_to_dashboard(client):
    """Valid login → 302 redirect to /dashboard."""
    _register(client, email="hp@example.com")

    resp = client.post(
        "/login",
        data={"email": "hp@example.com", "password": "supersecret"},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert "/dashboard" in resp.location


def test_post_login_wrong_password_shows_generic_error(client):
    """Right email, wrong password → same generic error as unknown email."""
    _register(client, email="wp@example.com")

    resp = client.post(
        "/login",
        data={"email": "wp@example.com", "password": "wrongpassword"},
    )
    assert b"Invalid email or password." in resp.data


def test_post_login_email_normalized_before_lookup(client):
    """Whitespace + mixed case on email still finds the user (Step 2 normalization)."""
    _register(client, name="Cased User", email="case@example.com")

    resp = client.post(
        "/login",
        data={"email": "  CASE@Example.com  ", "password": "supersecret"},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert "/dashboard" in resp.location


# -- Session persistence ------------------------------------------------------


def test_session_persists_across_requests(client):
    """After login, subsequent requests carry the session cookie."""
    _register(client, name="Persist User", email="persist@example.com")

    client.post(
        "/login",
        data={"email": "persist@example.com", "password": "supersecret"},
        follow_redirects=False,
    )
    # Now hit /dashboard — should be logged in
    resp = client.get("/dashboard")
    assert resp.status_code == 200
    assert b"Persist User" in resp.data


# -- /dashboard auth guard ----------------------------------------------------


def test_dashboard_redirects_to_login_when_logged_out(client):
    """Unauthenticated GET /dashboard → 302 to /login."""
    resp = client.get("/dashboard", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.location


def test_dashboard_renders_user_name_when_logged_in(client):
    """Logged-in GET /dashboard renders dashboard.html with the user's name."""
    _register(client, name="Dash User", email="dash@example.com")
    client.post(
        "/login",
        data={"email": "dash@example.com", "password": "supersecret"},
        follow_redirects=False,
    )

    resp = client.get("/dashboard")
    assert resp.status_code == 200
    assert b"Dash User" in resp.data


# -- /logout ------------------------------------------------------------------


def test_logout_clears_session_and_redirects_home(client):
    """Logged in → /logout → session cleared, 302 to /."""
    _register(client, name="Logout User", email="lo@example.com")
    client.post(
        "/login",
        data={"email": "lo@example.com", "password": "supersecret"},
        follow_redirects=False,
    )

    resp = client.get("/logout", follow_redirects=False)
    assert resp.status_code == 302
    # Relative path: ends with "/"
    assert resp.location.endswith("/")

    # After logout, /dashboard should redirect to /login (auth guard kicks in)
    resp2 = client.get("/dashboard", follow_redirects=False)
    assert resp2.status_code == 302
    assert "/login" in resp2.location


def test_logout_is_idempotent_when_logged_out(client):
    """Not logged in → /logout is a no-op redirect to /, no error."""
    resp = client.get("/logout", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.location.endswith("/")


# -- Navbar (session-aware) ---------------------------------------------------


def test_navbar_logged_out_shows_sign_in(client):
    """Landing page when logged out shows 'Sign in' and 'Get started'."""
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Sign in" in resp.data
    assert b"Get started" in resp.data
    assert b"Logout" not in resp.data


def test_navbar_logged_in_shows_user_and_logout_link(client):
    """Landing page when logged in shows user's name + Logout."""
    _register(client, name="Nav User", email="nav@example.com")
    client.post(
        "/login",
        data={"email": "nav@example.com", "password": "supersecret"},
        follow_redirects=False,
    )

    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Nav User" in resp.data
    assert b"Logout" in resp.data
    # Logged-out links should NOT be present (exact-match anchor tags).
    assert b">Sign in<" not in resp.data
    assert b">Get started<" not in resp.data


# -- Auth guards on /login and /register --------------------------------------


def _login(client, email="logintest@example.com", password="supersecret"):
    """Helper: register (no-op if exists) then sign in, leaving session active."""
    _register(client, email=email, password=password)
    client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


def test_login_redirects_to_dashboard_when_logged_in(client):
    """Signed-in user hitting GET /login is bounced to /dashboard."""
    _login(client, email="loggedin-login@example.com")

    resp = client.get("/login", follow_redirects=False)
    assert resp.status_code == 302
    assert "/dashboard" in resp.location


def test_register_redirects_to_dashboard_when_logged_in(client):
    """Signed-in user hitting GET /register is bounced to /dashboard."""
    _login(client, email="loggedin-register@example.com")

    resp = client.get("/register", follow_redirects=False)
    assert resp.status_code == 302
    assert "/dashboard" in resp.location


def test_post_login_when_logged_in_does_not_change_session(client):
    """Signed-in user posting to /login is bounced, session is not rewritten.

    Set up: user A is logged in. We POST credentials for a different user B
    to /login. Expected: 302 to /dashboard without touching session.user_id.
    Following GET /dashboard should still show user A's name, not user B's.
    """
    _register(client, name="Alice", email="alice@example.com", password="supersecret")
    _register(client, name="Bob", email="bob@example.com", password="supersecret")
    client.post(
        "/login",
        data={"email": "alice@example.com", "password": "supersecret"},
        follow_redirects=False,
    )

    # While signed in as Alice, try to log in as Bob.
    resp = client.post(
        "/login",
        data={"email": "bob@example.com", "password": "supersecret"},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert "/dashboard" in resp.location

    # Session should still belong to Alice (not Bob).
    dash = client.get("/dashboard")
    assert b"Alice" in dash.data
    assert b"Bob" not in dash.data


def test_post_register_when_logged_in_does_not_create_user(client, app):
    """Signed-in user posting to /register is bounced, no new row inserted."""
    _login(client, email="dup-register@example.com")
    email = "ghost-register@example.com"

    resp = client.post(
        "/register",
        data={"name": "Ghost User", "email": email, "password": "supersecret"},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert "/dashboard" in resp.location

    with app.app_context():
        from database.db import get_db
        conn = get_db()
        row = conn.execute(
            "SELECT id FROM users WHERE email = ?", (email,)
        ).fetchone()
        conn.close()
        assert row is None, "POST /register while logged in must not insert a user row"
