import re
import sqlite3
from datetime import datetime, timedelta

from flask import (Flask, flash, get_flashed_messages, redirect,
                   render_template, request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import get_db, init_db, seed_db
from database.queries import (
    get_category_breakdown,
    get_recent_transactions,
    get_summary_stats,
    get_user_by_id,
)

app = Flask(__name__)
# Required for session cookies. Hardcoded for the learning scaffold; a future
# step may move this to os.environ or a config file.
app.secret_key = "dev-secret-change-in-production"


# ------------------------------------------------------------------ #
# Database setup — runs once on startup, before the server accepts    #
# requests. init_db is idempotent; seed_db short-circuits if data     #
# already exists, so repeated launches never duplicate seed data.     #
# ------------------------------------------------------------------ #
with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    # Already signed in → bounce to dashboard rather than creating another account.
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    error = None
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # --- Validation (spec §11) ---
        if not name:
            error = "Please enter your name."
        elif len(name) > 80:
            error = "Name must be 80 characters or fewer."
        elif not email:
            error = "Please enter your email address."
        elif not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            error = "Please enter a valid email address."
        elif len(password) < 8:
            error = "Password must be at least 8 characters."

        if not error:
            conn = get_db()
            try:
                conn.execute(
                    "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                    (name, email, generate_password_hash(password)),
                )
                conn.commit()
            except sqlite3.IntegrityError:
                error = "An account with that email already exists."
            finally:
                conn.close()
            if not error:
                return redirect(url_for("login"))

    return render_template("register.html", error=error)


@app.route("/login", methods=["GET", "POST"])
def login():
    # Already signed in → bounce to dashboard rather than re-prompting.
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    error = None
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            error = "Please enter your email and password."
        else:
            conn = get_db()
            row = conn.execute(
                "SELECT id, password_hash FROM users WHERE email = ?",
                (email,),
            ).fetchone()
            conn.close()
            if row is None or not check_password_hash(row["password_hash"], password):
                # Generic error — never disclose which field failed.
                error = "Invalid email or password."
            else:
                session["user_id"] = row["id"]
                return redirect(url_for("dashboard"))

    return render_template("login.html", error=error)


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


@app.route("/dashboard")
def dashboard():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    return render_template("dashboard.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


@app.route("/profile")
def profile():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    user_id = session["user_id"]

    # ----- User info from the signed-in user's row -----------------------
    # Spec 05: backed by get_user_by_id (database/queries.py). Avatar
    # initial is a view-layer concern, computed here from the name.
    user_row = get_user_by_id(user_id)
    if user_row is None:
        # User row vanished (e.g. deleted in another session) — bounce to login.
        session.clear()
        return redirect(url_for("login"))

    display_name = user_row["name"] or "Spendly user"
    user_info = {
        "name": display_name,
        "email": user_row["email"],
        "member_since": user_row["member_since"],
        "avatar_initial": (display_name.strip()[:1] or "S").upper(),
    }

    # ----- Date filter handling (Spec 06) -------------------------------
    today = datetime.now().date()
    date_from = None
    date_to = None
    active_preset = "all"

    # Try to parse date_from
    date_from_raw = request.args.get("date_from")
    if date_from_raw:
        try:
            date_from = datetime.strptime(date_from_raw, "%Y-%m-%d").date()
        except ValueError:
            date_from = None

    # Try to parse date_to
    date_to_raw = request.args.get("date_to")
    if date_to_raw:
        try:
            date_to = datetime.strptime(date_to_raw, "%Y-%m-%d").date()
        except ValueError:
            date_to = None

    # Validate: if both provided, date_from must not be after date_to
    if date_from and date_to and date_from > date_to:
        flash("Start date must be before end date.")
        date_from = None
        date_to = None

    # Calculate preset ranges
    first_day_of_month = today.replace(day=1)
    three_months_ago = today - timedelta(days=90)
    six_months_ago = today - timedelta(days=180)

    presets = {
        "thismonth": {
            "label": "This Month",
            "date_from": first_day_of_month.isoformat(),
            "date_to": today.isoformat(),
        },
        "last3months": {
            "label": "Last 3 Months",
            "date_from": three_months_ago.isoformat(),
            "date_to": today.isoformat(),
        },
        "last6months": {
            "label": "Last 6 Months",
            "date_from": six_months_ago.isoformat(),
            "date_to": today.isoformat(),
        },
        "all": {
            "label": "All Time",
            "date_from": None,
            "date_to": None,
        },
    }

    # Determine which preset is active (if any)
    if date_from and date_to:
        for preset_key, preset in presets.items():
            if preset["date_from"] and preset["date_to"]:
                if date_from.isoformat() == preset["date_from"] and date_to.isoformat() == preset["date_to"]:
                    active_preset = preset_key
                    break
        else:
            # Custom range - not matching any preset
            active_preset = "custom"

    # ----- Live data from the database (Spec 05, filtered by date 06) ---
    summary = get_summary_stats(user_id, date_from=date_from, date_to=date_to)
    transactions = get_recent_transactions(user_id, limit=10, date_from=date_from, date_to=date_to)
    category_breakdown = get_category_breakdown(user_id, date_from=date_from, date_to=date_to)

    # Get flashed messages for errors
    filter_error = None
    if get_flashed_messages():
        filter_error = get_flashed_messages()[0] if get_flashed_messages() else None

    return render_template(
        "profile.html",
        user_info=user_info,
        summary=summary,
        transactions=transactions,
        category_breakdown=category_breakdown,
        date_from=date_from.isoformat() if date_from else None,
        date_to=date_to.isoformat() if date_to else None,
        active_preset=active_preset,
        presets=presets,
        filter_error=filter_error,
    )


@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


# ------------------------------------------------------------------ #
# Context processor — make `user` available in every template.       #
# Returns the currently signed-in user's row (id, name, email), or   #
# None if not logged in. The template's navbar uses this to switch    #
# between "Sign in / Get started" and "<name> / Logout".              #
# ------------------------------------------------------------------ #
@app.context_processor
def inject_user():
    user_id = session.get("user_id")
    if user_id is None:
        return {"user": None}
    conn = get_db()
    row = conn.execute(
        "SELECT id, name, email FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    conn.close()
    return {"user": row}


if __name__ == "__main__":
    app.run(debug=True, port=5001)
