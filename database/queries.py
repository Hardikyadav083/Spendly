"""Pure query helpers for the profile page.

Spec §05 — backend routes for profile page. No Flask imports: these helpers
take a user_id and return plain Python dicts/lists. Each helper opens its
own connection via get_db() and closes it before returning.

Conventions:
- All amounts returned as pre-formatted strings ("1,234.56") so templates
  never need to do arithmetic on display values.
- All SQL is parameterised; no string formatting into queries.
- Empty-state behaviour: callers must be able to render the profile for a
  brand-new user with no expenses without errors. Helpers return zeros,
  empty lists, or "—" sentinels rather than raising.
"""

from datetime import datetime

from database.db import get_db


# Fixed 7-category list from spec 01 §10. Used to keep the breakdown
# layout stable even when a user has no expenses in some categories.
CATEGORIES = [
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
]

_CATEGORY_SLUG = {name: name.lower() for name in CATEGORIES}

_MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


# -- Formatting helpers ------------------------------------------------------


def _format_amount(value):
    """Format a numeric amount as '1,234.56'. None and 0 both render as '0.00'."""
    return f"{float(value):,.2f}"


def _format_member_since(created_at):
    """Format users.created_at ('YYYY-MM-DD HH:MM:SS') as 'Month YYYY'.

    Spec: 'January 2026'. Slice the string to avoid locale pitfalls of
    strptime/strftime on Windows.
    """
    if not created_at:
        return "—"
    try:
        year = int(created_at[:4])
        month = int(created_at[5:7])
        return f"{_MONTH_NAMES[month - 1]} {year}"
    except (ValueError, IndexError):
        return "—"


def _format_date_short(date):
    """Format expenses.date ('YYYY-MM-DD') as 'Aug 18'."""
    if not date:
        return ""
    try:
        month = int(date[5:7])
        day = int(date[8:10])
        return f"{_MONTH_NAMES[month - 1][:3]} {day:02d}"
    except (ValueError, IndexError):
        return date


# -- Query helpers -----------------------------------------------------------


def get_user_by_id(user_id):
    """Return a dict with name, email, member_since for the given user_id.

    Returns None if no row exists — callers decide whether to redirect or
    fall back to placeholder values.
    """
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "name": row["name"],
            "email": row["email"],
            "member_since": _format_member_since(row["created_at"]),
        }
    finally:
        conn.close()


def get_summary_stats(user_id, date_from=None, date_to=None):
    """Return total_spent, transaction_count, top_category for a user.

    Empty-state: a user with no expenses gets
        {"total_spent": "0.00", "transaction_count": 0, "top_category": "—"}
    Top category is the single category with the highest SUM(amount).

    When date_from and date_to are both provided, filters to expenses within
    that inclusive date range.
    """
    conn = get_db()
    try:
        # Build WHERE clause with optional date filter
        base_where = "WHERE user_id = ?"
        params = [user_id]

        if date_from and date_to:
            base_where += " AND date BETWEEN ? AND ?"
            params.extend([date_from, date_to])

        total_row = conn.execute(
            f"SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS cnt "
            f"FROM expenses {base_where}",
            params,
        ).fetchone()

        if total_row["cnt"] == 0:
            return {
                "total_spent": "0.00",
                "transaction_count": 0,
                "top_category": "—",
            }

        top_row = conn.execute(
            f"SELECT category, SUM(amount) AS cat_total "
            f"FROM expenses {base_where} "
            f"GROUP BY category ORDER BY cat_total DESC, category ASC LIMIT 1",
            params,
        ).fetchone()

        return {
            "total_spent": _format_amount(total_row["total"]),
            "transaction_count": total_row["cnt"],
            "top_category": top_row["category"],
        }
    finally:
        conn.close()


def get_recent_transactions(user_id, limit=10, date_from=None, date_to=None):
    """Return up to `limit` most-recent transactions for a user, newest first.

    Each dict: {date, description, category, amount}. Empty-state: [].
    When date_from and date_to are both provided, filters to expenses within
    that inclusive date range.
    """
    conn = get_db()
    try:
        # Build WHERE clause with optional date filter
        base_where = "WHERE user_id = ?"
        params = [user_id]

        if date_from and date_to:
            base_where += " AND date BETWEEN ? AND ?"
            params.extend([date_from, date_to])

        rows = conn.execute(
            f"SELECT date, description, category, amount "
            f"FROM expenses {base_where} "
            f"ORDER BY date DESC, id DESC LIMIT ?",
            params + [limit],
        ).fetchall()
        return [
            {
                "date": _format_date_short(row["date"]),
                "description": row["description"] or "",
                "category": row["category"],
                "slug": _CATEGORY_SLUG.get(row["category"], row["category"].lower()),
                "amount": _format_amount(row["amount"]),
            }
            for row in rows
        ]
    finally:
        conn.close()


def get_category_breakdown(user_id, date_from=None, date_to=None):
    """Return per-category totals ordered by amount desc; pct integers sum to 100.

    Empty-state: a user with no expenses gets []. Categories that exist in
    the fixed CATEGORIES list but have zero spend for this user are skipped
    (the breakdown is meaningful only when there is at least one expense,
    per the spec's route-test expectations).

    Pct rounding rule (spec): integer rounding, with the largest category
    absorbing any rounding remainder so the values sum to exactly 100.

    When date_from and date_to are both provided, filters to expenses within
    that inclusive date range.
    """
    conn = get_db()
    try:
        # Build WHERE clause with optional date filter
        base_where = "WHERE user_id = ?"
        params = [user_id]

        if date_from and date_to:
            base_where += " AND date BETWEEN ? AND ?"
            params.extend([date_from, date_to])

        rows = conn.execute(
            f"SELECT category, SUM(amount) AS cat_total "
            f"FROM expenses {base_where} "
            f"GROUP BY category ORDER BY cat_total DESC",
            params,
        ).fetchall()

        if not rows:
            return []

        grand_total = sum(row["cat_total"] for row in rows)
        if grand_total == 0:
            return []

        # Initial rounded percentages (floor via int()).
        breakdown = [
            {
                "name": row["category"],
                "slug": _CATEGORY_SLUG.get(row["category"], row["category"].lower()),
                "amount": _format_amount(row["cat_total"]),
                "pct": int(row["cat_total"] / grand_total * 100),
            }
            for row in rows
        ]

        # Adjust the largest category (index 0) to absorb any rounding remainder
        # so the percentages sum to exactly 100.
        remainder = 100 - sum(item["pct"] for item in breakdown)
        if remainder:
            breakdown[0]["pct"] += remainder

        return breakdown
    finally:
        conn.close()
