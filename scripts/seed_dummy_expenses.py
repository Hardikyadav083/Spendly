"""Seed realistic dummy expenses for a given user.

Reads the existing users + expenses tables from spendly.db (via the
project's get_db() helper), spreads `count` expenses randomly across
the past `months` months, and inserts them in a single transaction.

Usage:
    python scripts/seed_dummy_expenses.py <user_id> <count> <months>
"""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

# Force UTF-8 on Windows so the rupee mark prints cleanly on cp1252 shells.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:  # pragma: no cover - non-Windows
    pass

# Make the repo root importable so we can use database.db.get_db().
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from database.db import get_db  # noqa: E402


# Category table — weights bias the distribution so Food dominates and
# Health / Entertainment stay rare.  Weights are relative; they don't
# need to sum to 100.  Realistic Indian ranges and example descriptions.
CATEGORIES = {
    "Food": {
        "weight": 30,
        "min": 50,
        "max": 800,
        "descriptions": [
            "Groceries from BigBazaar",
            "Lunch at office canteen",
            "Chai and samosa",
            "Dinner at Haldiram's",
            "Swiggy order",
            "Zomato delivery",
            "Sabzi-mandi veggies",
            "Dairy from local kirana",
        ],
    },
    "Transport": {
        "weight": 22,
        "min": 20,
        "max": 500,
        "descriptions": [
            "Metro card recharge",
            "Uber ride to airport",
            "Ola auto",
            "Petrol refill",
            "Rapido bike ride",
            "Auto rickshaw",
            "BMTC bus pass",
            "IRCTC train ticket",
        ],
    },
    "Bills": {
        "weight": 12,
        "min": 200,
        "max": 3000,
        "descriptions": [
            "Electricity bill (BESCOM)",
            "Airtel postpaid bill",
            "Jio Fiber recharge",
            "Gas cylinder booking",
            "Water bill",
            "DTH recharge",
            "Maintenance charges",
            "Insurance premium",
        ],
    },
    "Health": {
        "weight": 4,
        "min": 100,
        "max": 2000,
        "descriptions": [
            "Pharmacy (Apollo)",
            "Doctor consultation",
            "Lab tests",
            "Vitamins & supplements",
            "Dental checkup",
            "Eyeglasses",
        ],
    },
    "Entertainment": {
        "weight": 5,
        "min": 100,
        "max": 1500,
        "descriptions": [
            "Movie tickets (PVR)",
            "BookMyShow streaming",
            "Spotify subscription",
            "Netflix plan",
            "Gaming top-up",
            "Concert ticket",
        ],
    },
    "Shopping": {
        "weight": 10,
        "min": 200,
        "max": 5000,
        "descriptions": [
            "Amazon order",
            "Flipkart sale purchase",
            "New shoes (Bata)",
            "Myntra clothing",
            "Lenskart eyeglasses",
            "Ajio fashion haul",
            "D-Mart household",
        ],
    },
    "Other": {
        "weight": 17,
        "min": 50,
        "max": 1000,
        "descriptions": [
            "Household supplies",
            "Gift for friend",
            "Salon visit",
            "Laundry drop-off",
            "Petty cash",
            "Stationery",
            "Courier charges",
            "Donation at temple",
        ],
    },
}


def pick_category(rng: random.Random) -> str:
    names = list(CATEGORIES.keys())
    weights = [CATEGORIES[n]["weight"] for n in names]
    return rng.choices(names, weights=weights, k=1)[0]


def random_date_in_window(rng: random.Random, months: int) -> date:
    today = date.today()
    start = today.replace(day=1)
    # Walk back `months - 1` full months before the current one.
    for _ in range(months - 1):
        # day=1 ensures subtract() never underflows month boundaries.
        start = (start.replace(day=1) - timedelta(days=1)).replace(day=1)
    window_days = (today - start).days
    if window_days <= 0:
        return today
    return start + timedelta(days=rng.randint(0, window_days))


def user_exists(conn, user_id: int) -> bool:
    row = conn.execute(
        "SELECT 1 FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    return row is not None


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: /seed-expenses <user_id> <count> <months>")
        print("Example: /seed-expenses 1 50 6")
        return 2

    try:
        user_id = int(sys.argv[1])
        count = int(sys.argv[2])
        months = int(sys.argv[3])
    except ValueError:
        print("Usage: /seed-expenses <user_id> <count> <months>")
        print("Example: /seed-expenses 1 50 6")
        return 2

    if count <= 0 or months <= 0:
        print("count and months must be positive integers.")
        return 2

    conn = get_db()
    try:
        if not user_exists(conn, user_id):
            print(f"No user found with id {user_id}.")
            return 1

        rng = random.Random()
        rows = []
        for _ in range(count):
            cat = pick_category(rng)
            cfg = CATEGORIES[cat]
            # Two-decimal rounding — amount column is REAL.
            amount = round(rng.uniform(cfg["min"], cfg["max"]), 2)
            description = rng.choice(cfg["descriptions"])
            d = random_date_in_window(rng, months)
            rows.append((user_id, amount, cat, d.isoformat(), description))

        # Single transaction: rollback on any failure.
        try:
            conn.executemany(
                "INSERT INTO expenses (user_id, amount, category, date, description) "
                "VALUES (?, ?, ?, ?, ?)",
                rows,
            )
            conn.commit()
        except Exception as e:
            conn.rollback()
            print(f"Insert failed; rolled back. Error: {e}")
            return 1

        dates = sorted(r[3] for r in rows)
        print(f"Inserted {len(rows)} expenses for user {user_id}.")
        print(f"Date range: {dates[0]} to {dates[-1]}")

        # Sample of 5 — pull freshly from the DB so we see the actual
        # auto-increment ids assigned by SQLite.
        sample_rows = conn.execute(
            "SELECT id, user_id, amount, category, date, description "
            "FROM expenses WHERE user_id = ? ORDER BY id DESC LIMIT 5",
            (user_id,),
        ).fetchall()
        print("Sample (5 most recent inserted):")
        for r in sample_rows:
            print(
                f"  id={r['id']} | {r['date']} | Rs.{r['amount']:.2f} | "
                f"{r['category']:<14} | {r['description']}"
            )

        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())