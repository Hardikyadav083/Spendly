# Spec: Login and Logout

## 1. Overview

Implement session-based authentication so a registered user can sign in to Spendly, access authenticated pages, and sign out. This step wires up the `/login` POST handler with credential verification, the `/logout` handler that clears the session, and a minimal `/dashboard` placeholder that an authenticated user can land on after signing in. The navbar in `base.html` becomes session-aware: logged-out visitors see *Sign in* + *Get started*; signed-in users see their name and a *Logout* link.

This is **Step 3** of the Spendly roadmap. It builds on Step 2 (registration) and is required before every authenticated feature that follows (profile, expense CRUD).

Sessions are stored in a signed Flask cookie (`itsdangerous` is already a Werkzeug/Flask transitive dependency — no new pip packages needed). Password verification uses `werkzeug.security.check_password_hash`.

---

## 2. Depends on

- **Step 1 — Database setup** (`users` table with `id`, `name`, `email`, `password_hash`, `created_at`)
- **Step 2 — Registration** (`/register` POST handler stores Werkzeug-hashed passwords; `users` table is populated)

---

## 3. Routes

| Method | Path        | Description                                                                                       | Access         |
| ------ | ----------- | ------------------------------------------------------------------------------------------------- | -------------- |
| GET    | `/login`    | Render the login form                                                                              | public         |
| POST   | `/login`    | Verify credentials, create session, redirect to `/dashboard`                                       | public         |
| GET    | `/logout`   | Clear session, redirect to `/` (landing)                                                           | logged-in      |
| GET    | `/dashboard`| Render placeholder dashboard (logged-in users only)                                                | logged-in      |

- `/logout` was previously a placeholder returning a string. This step promotes it to a real handler that clears the session.
- `/dashboard` did not exist before this step. It is a placeholder that renders a basic authenticated page showing the user's name and the demo seed data. Real dashboard content (charts, summaries) belongs to a later step.
- All other placeholder routes (`/profile`, `/expenses/*`) remain unchanged in this step.

---

## 4. Database Schema

No database changes.

The `users` table from Step 1 already has every column this feature needs. Sessions are cookie-based — no `sessions` table required.

---

## 5. Validation & Behaviour

### Login

| Field      | Rule                                                                     |
| ---------- | ------------------------------------------------------------------------ |
| `email`    | Required, trimmed, lowercased before lookup                              |
| `password` | Required, verified against stored Werkzeug hash via `check_password_hash` |

Validation rules:

- Empty email or password → re-render form with `"Please enter your email and password."`
- Email not in DB **or** password mismatch → re-render form with the **same** generic message: `"Invalid email or password."` (deliberately vague — never disclose which field was wrong)
- Successful login → write `user_id` to `session`, redirect to `/dashboard`

### Logout

- Clears the entire session (`session.clear()`)
- Redirects to `/` (landing page) — HTTP 302
- Logout is idempotent — visiting `/logout` while already logged out just redirects to `/` without error

### Dashboard

- Requires a session (`user_id` present)
- If unauthenticated → redirect to `/login` (302). Preserves the user's intent by appending `?next=/dashboard` so login can return them after sign-in. *(Implementation note: in this step the post-login redirect simply goes to `/dashboard` and ignores `next`. Honoring `next` is acceptable but optional — flagged as a future polish.)*
- Renders `dashboard.html` with the user's `name` available in the template context

### Navbar (session-aware)

- Logged-out: show `Sign in` (links to `/login`) + `Get started` (links to `/register`) — existing behavior
- Logged-in: show the user's `name` + `Logout` link (links to `/logout`)
- Implemented in `base.html` via Jinja conditionals on `session.user_id`

---

## 6. Files to Change

- `app.py`
  - Import `session` from `flask`
  - Import `check_password_hash` from `werkzeug.security`
  - Add `app.secret_key` configuration (required for session cookies)
  - Update `/login` route to accept GET + POST
  - Promote `/logout` to a real handler
  - Add new `/dashboard` route with `@login_required`-style guard
- `templates/base.html`
  - Add session-aware navbar: show `Sign in` / `Get started` when logged out, show `{{ user.name }}` + `Logout` when logged in
  - Resolve the current user once at the top of the template (helper or inline `get_db()` query) so child templates can use `user` without re-querying
- `templates/login.html`
  - Replace hard-coded `action="/login"` with `action="{{ url_for('login') }}"`
  - Preserve existing `{% if error %}` block, `required` attributes, `autofocus` on `email`
- `templates/dashboard.html` *(new — see Files to Create)*
- `tests/test_login_logout.py` *(new — see Files to Create)*

---

## 7. Files to Create

- `templates/dashboard.html` — minimal authenticated landing page. Shows the user's name, a welcome message, and a placeholder note that real dashboard content (charts, summaries, expense list) ships in a later step. Extends `base.html`.
- `tests/test_login_logout.py` — pytest cases covering login success/failure paths, session creation, `/dashboard` auth guard, logout flow, and navbar state.

---

## 8. Dependencies

- No new pip packages
- `itsdangerous` (transitive dep of Flask) handles signed session cookies
- `check_password_hash` is in `werkzeug.security` (already a dependency)

---

## 9. Templates

- **Create:** `templates/dashboard.html` — extends `base.html`, displays `{{ user.name }}` and a placeholder body
- **Modify:** `templates/base.html` — navbar becomes session-aware
- **Modify:** `templates/login.html` — form action to `url_for('login')`; preserve error block and `required` attributes
- **Modify:** none of `register.html`, `landing.html`, `terms.html`, `privacy.html`

---

## 10. Rules for Implementation

- **No SQLAlchemy or ORMs** — use `sqlite3` directly via `database.db.get_db()`
- **Parameterised queries only** — every `?` placeholder, no f-strings or `.format()` in SQL
- **Passwords verified with Werkzeug** — `check_password_hash(stored_hash, submitted_password)` from `werkzeug.security`. Never compare hashes manually or use `==` on the hash string.
- **Generic login error message** — `"Invalid email or password."` for both "email not found" and "wrong password". Never tell the user which field failed.
- **Session secret** — `app.secret_key` must be set to a non-empty value. For this learning scaffold, a hardcoded literal is acceptable (e.g., `"dev-secret-change-in-production"`). A future step may move it to `os.environ` or a config file.
- **Constant-time comparison** — Werkzeug's `check_password_hash` is already constant-time; do not bypass it with `==`.
- **No auto-registration on bad login** — if the email does not exist, do not create a row. Render the generic error.
- **Session payload** — store only `user_id` (integer). Look up the full `users` row from the DB when `user.name` is needed in a template. Avoid serializing the password hash into the cookie.
- **Logout** — `session.clear()` is sufficient. No need to call `logout_user()` (no Flask-Login in this scaffold).
- **Auth guard for `/dashboard`** — implement as an inline check at the top of the route: if `session.get("user_id")` is missing, redirect to `/login`. No decorator needed; the route stays short.
- **CSRF** — out of scope for this step. Sessions are introduced here but CSRF protection (e.g., Flask-WTF or a per-form token) is deferred to a later iteration. Flagged as a known risk.
- **Use design tokens** — `.auth-error` class already exists and uses `var(--danger-light)` / `var(--danger)`. Do not add inline styles or new hex values.
- **All templates extend `base.html`** — `dashboard.html` and the unchanged templates already do
- **Routes use `url_for()` in templates** — never hardcoded paths
- **Navbar session-aware** — handled in `base.html` using Jinja conditionals on `session.user_id`; do not duplicate auth logic in child templates
- **Do not introduce Flask-Login or `current_user`** — Step 3 uses raw `flask.session` and the existing `users` table. Adding a user-management library is outside the scope of this step.

---

## 11. Error Handling

| Trigger                                       | Behavior                                                      |
| --------------------------------------------- | ------------------------------------------------------------- |
| Login: empty email or password                | Re-render form, error: `"Please enter your email and password."` |
| Login: email not found OR password mismatch   | Re-render form, error: `"Invalid email or password."` (generic)|
| Login: success                                | Set `session["user_id"]`, redirect to `/dashboard` (302)      |
| `/dashboard` while logged out                 | Redirect to `/login` (302)                                    |
| `/logout` while logged out                    | Redirect to `/` (302) — idempotent, no error                  |
| `/logout` while logged in                     | Clear session, redirect to `/` (302)                          |

The login form renders one combined error message — no field-level errors in this step. The template's existing `{% if error %}` block is preserved.

---

## 12. Definition of Done

- [ ] `GET /login` renders the form (regression check — existing behavior preserved)
- [ ] `POST /login` with valid credentials creates a session and 302-redirects to `/dashboard`
- [ ] `POST /login` with wrong password returns the generic "Invalid email or password." message, not a 500
- [ ] `POST /login` with an email that does not exist returns the same generic error
- [ ] `POST /login` with empty email or password returns the empty-field message
- [ ] After successful login, `session["user_id"]` is set and persists across requests in the same client
- [ ] `GET /dashboard` while logged in renders `dashboard.html` showing the user's name
- [ ] `GET /dashboard` while logged out 302-redirects to `/login`
- [ ] `GET /logout` while logged in clears the session and 302-redirects to `/`
- [ ] `GET /logout` while logged out is idempotent — 302 to `/`, no error
- [ ] Navbar shows `Sign in` / `Get started` when logged out, shows the user's name + `Logout` when logged in
- [ ] All SQL uses `?` placeholders — no f-strings, no `.format()`
- [ ] Password verification uses `check_password_hash`, never `==` on the hash
- [ ] `app.py` starts cleanly with `python app.py`; no import errors, no schema errors
- [ ] `pytest` passes with the new `tests/test_login_logout.py` suite (plus the existing `tests/test_registration.py` suite — no regressions)
- [ ] No new pip packages added to `requirements.txt`
- [ ] No hardcoded colors, fonts, or radii introduced — existing `.auth-error` stylesheet and CSS variables are reused
- [ ] All new templates extend `base.html`
- [ ] `templates/login.html` still uses `url_for('login')` in the form action
