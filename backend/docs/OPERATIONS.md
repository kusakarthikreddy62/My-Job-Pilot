# Operations: database, backups, recovery, limits

## Database
- **Local:** SQLite (`DATABASE_URL=sqlite:///./jobpilot.db`). Tables are created automatically (`AUTO_CREATE_TABLES=true`).
- **Production:** PostgreSQL on a host with a **persistent** database. Set `AUTO_CREATE_TABLES=false`; the Docker image runs `alembic upgrade head` before Uvicorn on every start, so migrations also run on Render plans without pre-deploy commands. A migration failure prevents the API from starting; expect health checks to wait for migrations to finish.
- **Changing the schema:** edit `app/db/models.py`, then `alembic revision --autogenerate -m "describe change"`, review the generated file, commit it. The first migration is `alembic/versions/0001_initial.py` (written by hand; verify with `alembic upgrade head` on an empty PostgreSQL before relying on it).
- If you already have a local SQLite file from an earlier draft, delete it (`jobpilot.db`) so new columns (`reminder_date`, `last_checked`) exist.

## Backups
- SQLite: `python scripts/backup_sqlite.py --keep 14` (safe while the app runs). Schedule it with Windows Task Scheduler or cron.
- PostgreSQL: `pg_dump "$DATABASE_URL" -Fc -f backup.dump` daily; many hosts also offer managed backups (check your plan; free tiers often do not).
- **Test your restore** at least once: SQLite — copy the backup file over `jobpilot.db` with the app stopped. PostgreSQL — `pg_restore --clean --no-owner -d "$DATABASE_URL" backup.dump`.

## Rate limits (per signed-in user, per process)
AI chat 12/min · interview AI 10/min · resume analysis 6/min · job search 20/min · link check 20/min · DOCX export 20/min.
The limiter is in memory. With more than one server instance, replace it with a shared store such as Redis.

## Privacy
Resumes are processed in memory and never stored. Logs record method and path only, never request bodies. Users can export or delete their data in the app (Privacy & data page, `GET /api/me/export`, `DELETE /api/me/data`). Deleting the Firebase sign-in account itself is a separate step in the Firebase console (or a future admin endpoint).

## Migrations in this release
- `0001_initial` creates all tables. `0002_statuses_and_indexes` renames the old tracker status `selected` to `offer` (data-preserving) and adds two composite indexes. Both are hand-written and have **not been executed yet**: run `alembic upgrade head` on an empty database first, and keep a backup before running on real data.
