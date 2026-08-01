/m# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

**Spendly** — a Flask-based personal expense tracker. Currently a teaching scaffold: most backend logic is stubbed as placeholder routes and a TODO-laden `database/db.py`. Front-end (templates + CSS + landing page modal) is more fleshed out.

## Running

```bash
# Activate venv (already created at ./venv)
source venv/Scripts/activate        # bash on Windows
# or: venv\Scripts\activate          # cmd

pip install -r requirements.txt      # only needed once
python app.py                        # serves on http://localhost:5001
```

`app.py` runs Flask in `debug=True` on **port 5001** (not the default 5000).

## Tests

```bash
pytest
```

Uses `pytest` + `pytest-flask`. Tests are not yet written.

## Architecture

Single Flask app, no blueprints.

- `app.py` — Flask app + routes. Includes **placeholder routes** (`/logout`, `/profile`, `/expenses/add`, `/expenses/<id>/edit`, `/expenses/<id>/delete`) that currently just return `"<Page> — coming in Step N"` strings. The numbering matches the steps in `file.md`.
- `database/db.py` — **stub**. Needs to implement `get_db()`, `init_db()`, `seed_db()` per the file's header comment. SQLite-backed (per `.gitignore` entry `expense_tracker.db`). `database/__init__.py` exists but is empty.
- `templates/base.html` — shared layout: navbar, `{% block content %}`, footer with Terms/Privacy links, loads `style.css` and `main.js`.
- `templates/landing.html` — public landing page (hero with embedded dashboard mock, features, CTA, YouTube modal).
- `templates/{login,register}.html` — auth forms styled with `.auth-*` classes.
- `templates/{terms,privacy}.html` — legal pages styled with `.legal-*` classes.
- `static/css/style.css` — single stylesheet for everything. Organized into sections: variables, reset, navbar, hero, mock dashboard, buttons, features, CTA, auth, footer, legal pages, modal, responsive. Uses CSS custom properties defined in `:root` (colors, fonts, radii, max widths).
- `static/js/main.js` — global JS (currently empty/minimal). Page-specific scripts live inline in `{% block scripts %}` of the relevant template (e.g. the landing-page modal).

## Conventions

- **Design tokens live in `style.css` `:root`** — never hardcode colors, fonts, or radii. The palette is a warm-paper / dark-ink / accent-green scheme with an amber secondary.
- **Fonts** — DM Serif Display (headings) + DM Sans (body), loaded from Google Fonts in `base.html`.
- **Vanilla JS only** — no JS framework, no build step. Page-specific JS goes in `{% block scripts %}` of the template that needs it.
- **Routes use `url_for()`** in templates, never hardcoded paths — keeps links in sync if a route is renamed.
- **YouTube placeholder** — `templates/landing.html` has `data-src="https://www.youtube.com/embed/dQw4w9WgXcQ"` on the modal iframe. Replace with the real demo URL when ready.
- **Type-it-in-comments pattern** — `app.py` and `database/db.py` use comment headers like `# Placeholder routes — students will implement these` and a numbered step list to scaffold the lesson progression.
- **Diagnostic warnings to ignore**: Pylance reports `flask` import as unresolved if the venv isn't picked up by your editor, and flags unused `id` params on the placeholder expense routes (lines ~50/55 in `app.py`) — both are expected.

## Reference

- `file.md` — long-form project notes / lesson plan. Read this if you need context on the intended step-by-step build order or the broader course this scaffold is part of.
