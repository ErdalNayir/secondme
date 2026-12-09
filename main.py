"""Uvicorn entry point (development / server mode).

    uvicorn main:app --reload --port 8765      # then open http://127.0.0.1:8765
    python main.py
For the desktop window use:  python -m secondme.desktop   (or `secondme` once installed)
"""

import sys
from pathlib import Path

# Make the src/ layout importable when running without an installed package.
project_root = Path(__file__).parent
src_path = project_root / "src"
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from secondme.api.app import create_app
from secondme.infrastructure.config.settings import settings

app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )
