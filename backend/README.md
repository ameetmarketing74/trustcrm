# backend

The FastAPI app. It serves the admin pages, whose templates and styles live in `../admin/`. How to run it is in the main `README.md`.

| Path | What it holds |
| --- | --- |
| `app/main.py` | The app, security headers, `/healthz` |
| `app/config.py`, `app/db.py` | Settings from the environment, database connection |
| `app/models/` | Tables and fixed lists |
| `app/routers/` | Pages and forms |
| `app/services/` | Login rules, session cookie, filters, audit log, encryption |
| `app/cli.py` | `create-admin` and `reset-admin` |
| `migrations/` | Alembic migrations |
| `tests/` | pytest |

After changing a model: `alembic revision --autogenerate -m "what changed"`, read the file it makes, then `alembic upgrade head`.
