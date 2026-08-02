# Spec: Registration

## 1. Overview

Implement the registration flow so a new visitor can create a Spendly account. The current `/register` route only renders the form (GET); this spec adds the POST handler that validates input, hashes the password with Werkzeug, inserts the user row, and redirects to `/login` on success. Error paths (missing fields, weak password, duplicate email) re-render the form with a clear inline message.

This is **Step 2** of the Spendly roadmap. It builds directly on the data layer from Step 1 (`users` table is already defined) and is required before login/logout (Step 3) and every authenticated feature that follows.

---

## 2. Depends on

- **Step 1 — Database setup** (`users` table exists with `name`, `email UNIQUE`, `password_hash`, `created_at` columns; `get_db()` helper available)

---

## 3. Routes

| Method | Path        | Description                                                                 | Access  |
| ------ | ----------- | --------------------------------------------------------------------------- | ------- |
| GET    | `/register` | Render the registration form                                                 | public  |
| POST   | `/register` | Validate input, hash password, insert user row, redirect to `/login`         | public  |

- No new routes beyond upgrading the existing `/register` to accept POST.
- All other placeholder routes (`/logout`, `/profile`, `/expenses/*`) remain unchanged in this step.

---

## 4. Database Schema

No database changes.

The `users` table from Step 1 already has every column this feature needs. The implementation must rely only on the existing schema — no migrations, no new tables, no new columns.

---

## 5. Validation Rules

| Field      | Rule                                                                     |
| ---------- | ------------------------------------------------------------------------ |
| `name`     | Required, trimmed, 1–80 characters                                       |
| `email`    | Required, trimmed, lowercase, contains exactly one `@`, valid TLD shape   |
| `password` | Required, minimum 8 characters, no other complexity rules in this step    |

Validation errors must surface **all** failing fields at once when possible (collect, then render once), so the user does not fix one field and discover another.

---

## 6. Files to Change

- `app.py`
  - Import `request`, `redirect`, `url_for` from `flask`
  - Import `generate_password_hash` from `werkzeug.security`
  - Import `sqlite3` for catching `IntegrityError` on duplicate email
  - Update the `/register` route to accept both `GET` and `POST`:
    - On GET: render `register.html` (existing behavior preserved)
    - On POST: read form → validate → hash → insert → redirect, or re-render with `error`
- `templates/register.html`
  - Replace the hard-coded `action="/register"` with `action="{{ url_for('register') }}"`
  - Already supports `{% if error %}` block — no other template changes needed in this step
- `tests/test_registration.py` *(new — see Files to Create)*

---

## 7. Files to Create

- `tests/__init__.py` — empty package marker so pytest discovers tests
- `tests/test_registration.py` — pytest cases covering the validation matrix and success path. Uses `pytest-flask`'s `app` fixture built off the existing `app` object.

---

## 8. Dependencies

- No new pip packages
- Use existing `flask`, `werkzeug.security`, `pytest`, `pytest-flask`

---

## 9. Templates

- **Modify:** `templates/register.html`
  - Change `<form method="POST" action="/register">` → `<form method="POST" action="{{ url_for('register') }}">`
  - Preserve existing `{% if error %}` block, `required` attributes, and `autofocus` on `name`
- **Create:** none
- **Modify:** none of `base.html`, `login.html`, `landing.html`, `terms.html`, `privacy.html` — registration is self-contained

---

## 10. Rules for Implementation

- **No SQLAlchemy or ORMs** — use `sqlite3` directly via `database.db.get_db()`
- **Parameterised queries only** — every `?` placeholder, no f-strings or `.format()` in SQL
- **Passwords hashed with Werkzeug** — `generate_password_hash(password)` from `werkzeug.security`, never stored in plaintext
- **CSRF** — out of scope for this step; the app does not yet use Flask-WTF or sessions. Flagged for follow-up when login (Step 3) introduces sessions.
- **Email handling** — trim whitespace and `lower()` before validation and insert, so `"  Foo@Bar.com  "` and `"foo@bar.com"` collide correctly on the UNIQUE constraint
- **Trim name** before length validation and insert
- **Duplicate-email path** — catch `sqlite3.IntegrityError` on insert; map to a friendly error message rather than a 500
- **Success path** — `redirect(url_for('login'))` (HTTP 302). Do not auto-login; that belongs to Step 3.
- **Use design tokens** — `.auth-error` class already exists and uses `var(--danger-light)` / `var(--danger)`. Do not add inline styles or new hex values.
- **All templates extend `base.html`** — the existing `register.html` already does; preserve this
- **Routes use `url_for()` in templates** — never hardcoded paths
- **Do not introduce sessions or `current_user` yet** — that is Step 3's job. The `/register` route must not call `session.permanent`, `login_user`, or set any cookies.

---

## 11. Error Handling

| Trigger                                | Behavior                                                       |
| -------------------------------------- | -------------------------------------------------------------- |
| Missing/empty `name`                   | Re-render form, error: `"Please enter your name."`             |
| `name` > 80 chars                      | Re-render form, error: `"Name must be 80 characters or fewer."`|
| Missing/empty `email`                  | Re-render form, error: `"Please enter your email address."`    |
| `email` missing `@` or `.` after `@`   | Re-render form, error: `"Please enter a valid email address."` |
| `password` < 8 chars                   | Re-render form, error: `"Password must be at least 8 characters."` |
| Email already registered               | Re-render form, error: `"An account with that email already exists."` |
| Successful insert                      | Redirect to `GET /login` (302)                                 |

The template renders one combined error message at a time in this step — multiple fields failing is acceptable but the message identifies which one. (A future iteration can switch to field-level errors if needed.)

---

## 12. Definition of Done

- [ ] `GET /register` renders the form (regression check — existing behavior preserved)
- [ ] `POST /register` with valid name, email, password inserts a row into `users` and redirects (302) to `/login`
- [ ] The stored `password_hash` is a Werkzeug hash — never plaintext, never the user's literal password
- [ ] Inserting a second account with the same email (case-insensitive, after trim) fails with the friendly duplicate-email message, not a 500
- [ ] Each validation rule (missing name, missing email, malformed email, short password) returns the form with the matching error message
- [ ] Email is trimmed and lowercased before insert so `"Foo@Bar.com"` and `"foo@bar.com"` collide on UNIQUE
- [ ] All SQL uses `?` placeholders — no f-strings, no `.format()`
- [ ] `app.py` starts cleanly with `python app.py`; no import errors, no schema errors
- [ ] `pytest` passes with the new `tests/test_registration.py` suite
- [ ] No new pip packages added to `requirements.txt`
- [ ] No hardcoded colors, fonts, or radii introduced — existing `.auth-error` stylesheet and CSS variables are reused
- [ ] `templates/register.html` still extends `base.html` and uses `url_for('register')` in the form action
