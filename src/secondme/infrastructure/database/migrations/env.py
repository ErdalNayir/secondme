"""Alembic environment (runs from the app at startup and from scripts/manage_db.py).

The caller passes an open connection in config.attributes["connection"]; offline
SQL generation uses the configured URL.
"""

from alembic import context

from secondme.infrastructure.database import models  # noqa: F401  (registers tables)
from secondme.infrastructure.database.base import Base

config = context.config
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(url=config.get_main_option("sqlalchemy.url"), target_metadata=target_metadata,
                      literal_binds=True, compare_type=True, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is None:
        from sqlalchemy import create_engine

        connection = create_engine(config.get_main_option("sqlalchemy.url")).connect()
    # render_as_batch: lets ALTERs work on SQLite too (table rebuild).
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
