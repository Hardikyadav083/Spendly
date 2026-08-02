"""Tests for the /register route.

Covers spec §11 (error handling) and §12 (definition of done).
The conftest.py fixture swaps database.db.DB_PATH to a tmp file so these
tests never touch the real spendly.db.
"""


# -- GET -----------------------------------------------------------------------


def test_get_register_renders_form(client):
    """Regression: GET /register still renders the form unchanged."""
    resp = client.get("/register")
    assert resp.status_code == 200
    assert b"Create your account" in resp.data
    assert b'name="email"' in resp.data
    assert b'name="password"' in resp.data
    # Form action should be the url_for output, not a hardcoded path
    assert b'action="/register"' in resp.data


# -- Happy path ---------------------------------------------------------------


def test_post_valid_creates_user_and_redirects(client, app):
    """Happy path: 302 redirect to /login + row inserted with hashed password."""
    resp = client.post(
        "/register",
        data={
            "name": "Test User",
            "email": "test@example.com",
            "password": "supersecret",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert "/login" in resp.location

    with app.app_context():
        from database.db import get_db
        conn = get_db()
        row = conn.execute(
            "SELECT name, email, password_hash FROM users WHERE email = ?",
            ("test@example.com",),
        ).fetchone()
        assert row is not None
        assert row["name"] == "Test User"
        assert row["password_hash"] != "supersecret"  # not plaintext
        assert row["password_hash"].startswith(("pbkdf2:", "scrypt:", "argon2:"))


# -- Name validation ----------------------------------------------------------


def test_post_missing_name_shows_error(client):
    resp = client.post(
        "/register",
        data={
            "name": "",
            "email": "noname@example.com",
            "password": "supersecret",
        },
    )
    assert resp.status_code == 200
    assert b"Please enter your name." in resp.data


def test_post_whitespace_only_name_shows_error(client):
    """Whitespace-only name should fail after strip() — same error as empty."""
    resp = client.post(
        "/register",
        data={
            "name": "   ",
            "email": "ws@example.com",
            "password": "supersecret",
        },
    )
    assert b"Please enter your name." in resp.data


def test_post_exactly_eighty_char_name_accepted(client):
    """Boundary: 80 chars is the max, must be accepted."""
    name = "x" * 80
    resp = client.post(
        "/register",
        data={
            "name": name,
            "email": "longname@example.com",
            "password": "supersecret",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 302


def test_post_name_over_80_chars_rejected(client):
    """Boundary: 81 chars is rejected with the spec's exact message."""
    name = "x" * 81
    resp = client.post(
        "/register",
        data={
            "name": name,
            "email": "tooshort@example.com",
            "password": "supersecret",
        },
    )
    assert b"Name must be 80 characters or fewer." in resp.data


# -- Email validation ---------------------------------------------------------


def test_post_missing_email_shows_error(client):
    resp = client.post(
        "/register",
        data={
            "name": "Test User",
            "email": "",
            "password": "supersecret",
        },
    )
    assert b"Please enter your email address." in resp.data


def test_post_malformed_email_no_at_shows_error(client):
    resp = client.post(
        "/register",
        data={
            "name": "Test User",
            "email": "not-an-email",
            "password": "supersecret",
        },
    )
    assert b"Please enter a valid email address." in resp.data


def test_post_email_with_multiple_at_signs_rejected(client):
    """Spec: 'contains exactly one @' — multiple @ should fail regex."""
    resp = client.post(
        "/register",
        data={
            "name": "Test User",
            "email": "foo@bar@baz.com",
            "password": "supersecret",
        },
    )
    assert b"Please enter a valid email address." in resp.data


def test_post_email_no_tld_rejected(client):
    """Address like 'foo@bar' lacks a TLD shape — must be rejected."""
    resp = client.post(
        "/register",
        data={
            "name": "Test User",
            "email": "foo@bar",
            "password": "supersecret",
        },
    )
    assert b"Please enter a valid email address." in resp.data


def test_post_email_trimmed_before_insert(client, app):
    """Leading/trailing whitespace should be stripped from email before insert."""
    client.post(
        "/register",
        data={
            "name": "Trim User",
            "email": "  trimmed@example.com  ",
            "password": "supersecret",
        },
    )
    with app.app_context():
        from database.db import get_db
        conn = get_db()
        row = conn.execute(
            "SELECT email FROM users WHERE email = ?",
            ("trimmed@example.com",),
        ).fetchone()
        assert row is not None
        assert row["email"] == "trimmed@example.com"


# -- Password validation ------------------------------------------------------


def test_post_short_password_shows_error(client):
    resp = client.post(
        "/register",
        data={
            "name": "Test User",
            "email": "short@example.com",
            "password": "short",
        },
    )
    assert b"Password must be at least 8 characters." in resp.data


def test_post_exactly_eight_char_password_accepted(client):
    """Boundary: 8 chars is the minimum, must be accepted."""
    resp = client.post(
        "/register",
        data={
            "name": "Edge User",
            "email": "edge@example.com",
            "password": "12345678",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 302


def test_post_password_is_hashed_not_plaintext(client, app):
    """Defensive: confirm the stored hash is not the literal password."""
    plain = "supersecret"
    client.post(
        "/register",
        data={
            "name": "Hash User",
            "email": "hash@example.com",
            "password": plain,
        },
    )
    with app.app_context():
        from database.db import get_db
        conn = get_db()
        row = conn.execute(
            "SELECT password_hash FROM users WHERE email = ?",
            ("hash@example.com",),
        ).fetchone()
        assert row["password_hash"] != plain
        assert len(row["password_hash"]) > 50  # pbkdf2 hashes are ~80+ chars


# -- Duplicate email ----------------------------------------------------------


def test_post_duplicate_email_shows_error(client):
    """Same email twice → second attempt fails with friendly message."""
    client.post(
        "/register",
        data={
            "name": "First User",
            "email": "dup@example.com",
            "password": "supersecret",
        },
    )
    resp = client.post(
        "/register",
        data={
            "name": "Second User",
            "email": "dup@example.com",
            "password": "anothersecret",
        },
    )
    assert b"An account with that email already exists." in resp.data
    assert resp.status_code == 200  # not 500


def test_post_duplicate_email_case_insensitive(client):
    """'Foo@Bar.com' then 'foo@bar.com' should collide via lower() normalization."""
    client.post(
        "/register",
        data={
            "name": "Cased User",
            "email": "Foo@Bar.com",
            "password": "supersecret",
        },
    )
    resp = client.post(
        "/register",
        data={
            "name": "Lower User",
            "email": "foo@bar.com",
            "password": "supersecret",
        },
    )
    assert b"An account with that email already exists." in resp.data
