"""Database engine and session factory."""

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from secondme.infrastructure.config.settings import settings

engine_kwargs = {}
if settings.database_url.startswith("sqlite"):
    # SQLite connections are single-thread by default; FastAPI serves sync
    # work from a thread pool, so cross-thread usage must be allowed.
    # timeout: the app, the MCP server and hooks may write at the same time.
    engine_kwargs["connect_args"] = {"check_same_thread": False, "timeout": 15}

engine = create_engine(settings.database_url, pool_pre_ping=True, **engine_kwargs)

if settings.database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _sqlite_wal(dbapi_connection, _record):
        # WAL: readers never block the writer (app + MCP + hooks + runner share the file).
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()

# expire_on_commit=False keeps returned objects usable after commit.
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def create_schema() -> None:
    """Bring the database to the latest schema (Alembic; converts a single-user DB once)."""
    from secondme.infrastructure.database.migrate import migrate

    migrate(engine, settings_file=settings.runtime_settings_path)
