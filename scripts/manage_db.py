"""Database management CLI (migrations live in src/secondme/infrastructure/database/migrations).

Usage:
    python scripts/manage_db.py upgrade                 # apply all migrations (also done at app startup)
    python scripts/manage_db.py downgrade               # revert one revision
    python scripts/manage_db.py revision "add_orders"   # autogenerate a migration from model changes
    python scripts/manage_db.py current                 # show the current revision
"""

import argparse
import sys
from pathlib import Path

# Make the src/ layout importable when running without an installed package.
project_root = Path(__file__).resolve().parent.parent
src_path = project_root / "src"
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from alembic import command

from secondme.infrastructure.config.settings import settings
from secondme.infrastructure.database.migrate import alembic_config, migrate
from secondme.infrastructure.database.session import engine


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Manage SecondMe database migrations.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("upgrade", help="Apply all migrations.")
    down = sub.add_parser("downgrade", help="Revert migrations down to a revision.")
    down.add_argument("--revision", default="-1")
    rev = sub.add_parser("revision", help="Autogenerate a new migration.")
    rev.add_argument("message")
    sub.add_parser("current", help="Show the current revision.")
    args = parser.parse_args(argv)

    if args.command == "upgrade":
        migrate(engine, settings_file=settings.runtime_settings_path)
        print("Database upgraded")
        return 0
    config = alembic_config(engine.url.render_as_string(hide_password=False))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        if args.command == "downgrade":
            command.downgrade(config, args.revision)
        elif args.command == "revision":
            command.revision(config, message=args.message, autogenerate=True)
        else:
            command.current(config, verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
