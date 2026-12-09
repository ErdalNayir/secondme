"""Bring the database to the latest schema at startup (SQLite or Postgres).

Three cases:
  * fresh database          -> alembic upgrade head
  * already managed         -> alembic upgrade head
  * single-user (pre-1.0)   -> copy the rows out, build the new schema, put them back
                               into a "legacy" personal workspace that the first user
                               to sign up claims. Nothing is lost.
"""

from __future__ import annotations

import json
from pathlib import Path

from alembic import command
from alembic.config import Config
from loguru import logger
from sqlalchemy import MetaData, Table, inspect

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
LEGACY_WORKSPACE_ID = "legacy"
LEGACY_TABLES = ("resources", "skills", "agents", "teams", "activity", "memories")


def alembic_config(url: str) -> Config:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


def upgrade(engine, revision: str = "head") -> None:
    config = alembic_config(engine.url.render_as_string(hide_password=False))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, revision)


def migrate(engine, settings_file: Path | None = None) -> None:
    tables = set(inspect(engine).get_table_names())
    if "alembic_version" in tables or not (tables & set(LEGACY_TABLES)):
        upgrade(engine)
        return
    _migrate_legacy(engine, tables, settings_file)


def _migrate_legacy(engine, tables: set[str], settings_file: Path | None) -> None:
    logger.warning("Single-user database found: upgrading to the multi-user schema (data is kept)")
    legacy = MetaData()
    saved: dict[str, list[dict]] = {}
    with engine.connect() as connection:
        for name in LEGACY_TABLES:
            if name in tables:
                table = Table(name, legacy, autoload_with=connection)
                saved[name] = [dict(row._mapping) for row in connection.execute(table.select())]
    with engine.begin() as connection:
        for name in LEGACY_TABLES:
            if name in saved:
                legacy.tables[name].drop(connection)

    upgrade(engine)

    from secondme.infrastructure.database.base import Base
    from secondme.infrastructure.database.models import WorkspaceModel  # noqa: F401  (registers tables)
    from secondme.infrastructure.security import encrypt_secret

    with engine.begin() as connection:
        connection.execute(Base.metadata.tables["workspaces"].insert().values(
            id=LEGACY_WORKSPACE_ID, name="Personal", kind="personal", owner_id="", settings={},
            created_at=_now()))
        for name, rows in saved.items():
            target = Base.metadata.tables[name]
            columns = {c.name for c in target.columns}
            for row in rows:
                values = {k: _jsonish(v) for k, v in row.items() if k in columns}
                values.update(workspace_id=LEGACY_WORKSPACE_ID, created_by="")
                for column in target.columns:  # fill new NOT NULL columns
                    if column.name not in values and not column.nullable and column.default is not None:
                        arg = column.default.arg
                        values[column.name] = arg(None) if callable(arg) else arg
                connection.execute(target.insert().values(**values))

        # settings.json providers -> encrypted providers of the legacy workspace
        if settings_file and settings_file.exists():
            try:
                data = json.loads(settings_file.read_text(encoding="utf-8"))
                for provider in data.get("providers", []):
                    connection.execute(Base.metadata.tables["providers"].insert().values(
                        id=provider["id"], name=provider.get("name", ""), type=provider["type"],
                        model=provider.get("model", ""), base_url=provider.get("base_url", ""),
                        api_key_enc=encrypt_secret(provider.get("api_key", ""), provider["id"]),
                        workspace_id=LEGACY_WORKSPACE_ID, created_by="", created_at=_now()))
                connection.execute(Base.metadata.tables["workspaces"].update()
                                   .where(Base.metadata.tables["workspaces"].c.id == LEGACY_WORKSPACE_ID)
                                   .values(settings={k: data.get(k) for k in
                                                     ("default_provider_id", "enrich_provider_id", "ai_max_iterations")
                                                     if k in data}))
                settings_file.rename(settings_file.with_suffix(".migrated.json"))
            except Exception as exc:
                logger.warning(f"Could not migrate {settings_file}: {exc}")
    logger.info(f"Legacy data moved into workspace '{LEGACY_WORKSPACE_ID}': " +
                ", ".join(f"{k}={len(v)}" for k, v in saved.items()))


def _jsonish(value):
    if isinstance(value, str) and value[:1] in "[{":
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


def _now():
    from corewishlib.utils import utc_now_naive

    return utc_now_naive()
