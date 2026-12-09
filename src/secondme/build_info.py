"""Which code is running: changes whenever SecondMe's files change (an update, or a code edit).

The window compares it with the background server's; an older server is restarted, so the
UI and the API never drift apart (new page + old server = features that silently do nothing).
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path


def _compute() -> str:
    if getattr(sys, "frozen", False):  # packaged app: the executable itself
        exe = Path(sys.executable)
        return hashlib.sha1(f"{exe.stat().st_size}:{exe.stat().st_mtime_ns}".encode()).hexdigest()[:12]
    package = Path(__file__).parent
    stamps = sorted(f"{p.relative_to(package)}:{p.stat().st_mtime_ns}" for p in package.rglob("*.py")
                    if "__pycache__" not in p.parts)
    return hashlib.sha1("|".join(stamps).encode()).hexdigest()[:12]


BUILD = _compute()
