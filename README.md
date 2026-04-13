<!-- SPDX-FileCopyrightText: 2026 Bora Yarkın -->
<!-- SPDX-License-Identifier: GPL-3.0-only -->

# DETYS

DETYS is a Flask application for running a campus club and events portal. It provides distinct experiences for main admins, club managers, and students with dashboards, notifications, event tooling, polls, and messaging.

## What you get
- Role-aware dashboards for admins, club managers, and students.
- Club directory with approval workflow, membership requests, and internal club messages.
- Event management with capacity + waitlist handling, categories, feedback, resources, and polls.
- In-app notifications (plus reminder jobs via APScheduler) and bookmarks for clubs/events.
- Basic posts for announcements and a contact form for reaching administrators.
- Local vendor assets (Bootstrap 5, Font Awesome, Quill, self-hosted fonts) that refresh automatically on startup.

## Tech stack
- Python 3.8+, Flask, SQLAlchemy, Alembic (Flask-Migrate), Flask-Login, Flask-WTF, Flask-Mail, Flask-APScheduler.
- PostgreSQL recommended for development/production.
- Frontend: Bootstrap 5, Font Awesome, Quill rich text editor.

## Quick start (PostgreSQL)
1. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # or .venv\Scripts\activate on Windows
   pip install -r requirements.txt
   ```
2. Copy env defaults and set secrets (Flask loads both `.env` and `instance/.env`):
   ```bash
   cp .env.example instance/.env
   # update SECRET_KEY and provide a full DATABASE_URL, e.g.:
   # DATABASE_URL=postgresql+psycopg://detys:your_password@localhost:5432/detys
   # set ALLOW_REMOTE_ASSET_DOWNLOADS=false if you need to skip startup vendor downloads (offline/off-repo)
   ```
3. Start Postgres (Docker example):
   ```bash
   docker run -d --name detys_postgres \
     -e POSTGRES_DB=detys \
     -e POSTGRES_USER=detys \
     -e POSTGRES_PASSWORD=your_password \
     -v detyspgdata:/var/lib/postgresql/data \
     -p 5432:5432 postgres:16
   ```
4. Apply migrations (already present in the repo):
   ```bash
   flask db upgrade
   ```
5. Run the app:
   ```bash
   flask run  # FLASK_APP=run.py is already in .flaskenv/.env.example
   ```

## Paths and data
- `instance/` holds your database, uploads, event resources, and exports (gitignored).
- Vendor assets (JS/CSS/fonts/icons) live in `app/static/vendor`; they refresh on app startup by default. Set `ALLOW_REMOTE_ASSET_DOWNLOADS=false` to disable remote pulls.
- Background jobs (reminders and asset refresh) run inside the app process using APScheduler.

## Docker (no compose) examples
Run the app and Postgres on an isolated Docker network. These examples mount your local project into the container so code changes are reflected live. Remove or adjust mounts if you prefer an image-only workflow.

### Windows (PowerShell)
```powershell
docker network create detysnet
docker run -d --name detys_postgres --network detysnet `
  -e POSTGRES_DB=detys `
  -e POSTGRES_USER=detys `
  -e POSTGRES_PASSWORD=your_password `
  -v detyspgdata:/var/lib/postgresql/data `
  -p 5432:5432 postgres:16

# Assumes your project lives at D:\srv\DETYS and instance/.env has DATABASE_URL
docker run -d --name detys --network detysnet --restart=always `
  -p 8080:5000 `
  -v D:\srv\DETYS:/app `
  -w /app `
  python:3.11 bash -c "pip install --no-cache-dir -r requirements.txt && python -m flask run --host=0.0.0.0 --port=5000"
```

### macOS/Linux
```bash
docker network create detysnet
docker run -d --name detys_postgres --network detysnet \
  -e POSTGRES_DB=detys \
  -e POSTGRES_USER=detys \
  -e POSTGRES_PASSWORD=your_password \
  -v detyspgdata:/var/lib/postgresql/data \
  -p 5432:5432 postgres:16

# Assumes your project lives at ~/srv/DETYS and instance/.env has DATABASE_URL
docker run -d --name detys --network detysnet --restart=always \
  -p 8080:5000 \
  -v ~/srv/DETYS:/app \
  -w /app \
  python:3.11 bash -c "pip install --no-cache-dir -r requirements.txt && python -m flask run --host=0.0.0.0 --port=5000"
```

Make sure `instance/.env` includes a `DATABASE_URL` pointing at the containerized Postgres (for the commands above: `postgresql+psycopg://detys:your_password@detys_postgres:5432/detys`) and a unique `SECRET_KEY`.

## Development notes
- Migrations: `flask db migrate -m "message"` to create revisions; `flask db downgrade` to roll back.
- Tests: set `DATABASE_URL` to a test database and run `pytest`.
- Running via Python: `python run.py` works too; debug mode respects `FLASK_DEBUG` in `.flaskenv`.

## Project health
- Changelog: [CHANGELOG.md](CHANGELOG.md)
- Contributing guide: [.github/CONTRIBUTING.md](.github/CONTRIBUTING.md)
- Code of conduct: [.github/CODE_OF_CONDUCT.md](.github/CODE_OF_CONDUCT.md)
- Security policy: [.github/SECURITY.md](.github/SECURITY.md)
- Support guide: [.github/SUPPORT.md](.github/SUPPORT.md)
- Copyright and third-party notice: [COPYRIGHT.md](COPYRIGHT.md)
- License: [LICENSE](LICENSE)

## Troubleshooting
- `RuntimeError: DATABASE_URL must be set`: ensure `DATABASE_URL` is defined in `.env` or `instance/.env`.
- Postgres connection refused: confirm the container/service is running and credentials match `DATABASE_URL`.
- Missing vendor assets: keep `app/static/vendor` checked in or ensure `ALLOW_REMOTE_ASSET_DOWNLOADS` is true (default) when the app starts with network access.

## Dev helper CLI
Use the built-in helper to stand up local folders, seed data, and refresh assets:

```bash
python cli.py init-instance      # creates instance folders and prompts for DATABASE_URL/SECRET_KEY
python cli.py seed               # prompts for DB URL + admin credentials, then runs populate script
python cli.py refresh-assets     # refreshes vendored frontend assets locally
```
