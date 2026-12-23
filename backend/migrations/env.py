"""Alembic setup. The database address comes from DATABASE_URL, never from alembic.ini."""

from logging.config import fileConfig

from alembic import context

from app.db import get_engine
from app.models import metadata

if context.config.config_file_name:
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)

if context.is_offline_mode():
    raise SystemExit("Offline migrations are not set up. Run against a dev database.")

with get_engine().connect() as connection:
    context.configure(connection=connection, target_metadata=metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
