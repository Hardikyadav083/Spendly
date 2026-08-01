import sqlite3
from pathlib import Path

from werkzeug.security import generate_password_hash


# Project-root location of the SQLite file. Resolved from this file's path so the
# DB always lands in the repo root regardless of the working directory the app
# is launched from.
DB_PATH = Path(__file__).resolve().parent.parent / "spendly.db"


def get_db() -> sqlite3.Connection:
    """Return a SQLite connection with Row factory + foreign keys enabled.

    Spec §5A: dictionary-like row access, PRAGMA foreign_keys = ON.
    Caller is responsible for closing the connection.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create both tables if they don't already exist (spec §5B).

    Safe to call multiple times thanks to IF NOT EXISTS.
    """
    conn = get_db()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT    NOT NULL,
            email         TEXT    NOT NULL UNIQUE,
            password_hash TEXT    NOT NULL,
            created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS expenses (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            amount      REAL    NOT NULL,
            category    TEXT    NOT NULL,
            date        TEXT    NOT NULL,
            description TEXT,
            created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        """
    )
    conn.commit()
    conn.close()


def seed_db() -> None:
    """Insert the demo user + 8 sample expenses once (spec §5C).

    Returns early if the users table already has any rows, so repeated
    startups never duplicate seed data.
    """
    conn = get_db()
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
        conn.close()
        return

    # Demo user — password is "demo123" (hashed via werkzeug per spec §11).
    conn.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        ("Demo User", "demo@spendly.com", generate_password_hash("demo123")),
    )
    demo_user_id = conn.execute(
        "SELECT id FROM users WHERE email = ?", ("demo@spendly.com",)
    ).fetchone()["id"]

    # 8 sample expenses covering every category in spec §10, spread across the
    # current month. All linked to the demo user via parameterized SQL.
    sample_expenses = [
        (demo_user_id, 250.00,  "Food",          "2026-08-01", "Groceries"),
        (demo_user_id, 120.50,  "Transport",     "2026-08-03", "Metro card top-up"),
        (demo_user_id, 1800.00, "Bills",         "2026-08-05", "Electricity bill"),
        (demo_user_id, 450.00,  "Health",        "2026-08-07", "Pharmacy"),
        (demo_user_id, 599.00,  "Entertainment", "2026-08-10", "Movie tickets"),
        (demo_user_id, 1499.00, "Shopping",      "2026-08-12", "New shoes"),
        (demo_user_id, 200.00,  "Other",         "2026-08-15", "Misc"),
        (demo_user_id, 350.00,  "Food",          "2026-08-18", "Dinner out"),
    ]
    conn.executemany(
        "INSERT INTO expenses (user_id, amount, category, date, description) "
        "VALUES (?, ?, ?, ?, ?)",
        sample_expenses,
    )
    conn.commit()
    conn.close()
