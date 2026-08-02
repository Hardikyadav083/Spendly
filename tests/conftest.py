"""Pytest fixtures for Spendly.

Critical: ``app.py`` runs ``init_db()`` and ``seed_db()`` at import time
against ``database.db.DB_PATH``. To avoid polluting the real ``spendly.db``
in the repo root, we monkeypatch ``DB_PATH`` to a per-session tmp file
*before* importing the app module.
"""

import pytest


@pytest.fixture(scope="session")
def app(tmp_path_factory):
    """Import the Flask app with a fresh tmp SQLite DB for the test session."""
    db_file = tmp_path_factory.mktemp("data") / "test.db"

    # Patch DB_PATH BEFORE importing app, so init_db / seed_db run against
    # the tmp file rather than the real spendly.db at the repo root.
    import database.db as db_module
    db_module.DB_PATH = db_file

    from app import app as flask_app  # noqa: E402
    yield flask_app

    # Cleanup: tmp_path is removed automatically; tmp file goes with it.


@pytest.fixture
def client(app):
    """Per-test Flask test client wrapping the session app."""
    return app.test_client()
