"""Build the SecondMe desktop app for the current OS with PyInstaller.

    python packaging/build.py            # windowed app (no console)
    python packaging/build.py --console  # keep a console window (debugging)

Output:
    Windows : dist/SecondMe/SecondMe.exe        + dist/SecondMe-windows.zip
    macOS   : dist/SecondMe.app                 + dist/SecondMe-macos.zip
    Linux   : dist/SecondMe/SecondMe            + dist/SecondMe-linux.tar.gz

PyInstaller cannot cross-compile: build each OS on that OS (or let the
GitHub Actions workflow in .github/workflows/desktop-build.yml do all three).
"""

import argparse
import os
import platform
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--console", action="store_true", help="keep a console window for logs")
    args = parser.parse_args()

    import PyInstaller.__main__

    system = platform.system().lower()
    static = SRC / "secondme" / "web" / "static"
    migrations = SRC / "secondme" / "infrastructure" / "database" / "migrations"
    # Editable installs (pip install -e) are invisible to PyInstaller's import
    # analysis: point it at corewishlib's source folder explicitly.
    import corewishlib

    corewishlib_root = Path(corewishlib.__file__).resolve().parent.parent
    pyinstaller_args = [
        str(ROOT / "packaging" / "launcher.py"),
        "--name", "SecondMe",
        "--icon", str(ROOT / "packaging" / "assets" / "secondme.ico"),
        "--noconfirm", "--clean", "--onedir",
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
        "--specpath", str(ROOT / "build"),
        "--paths", str(SRC),
        "--paths", str(corewishlib_root),
        "--add-data", f"{static}{os.pathsep}secondme/web/static",
        # Alembic loads migrations from files, so they ship as data (not as compiled modules).
        "--add-data", f"{migrations}{os.pathsep}secondme/infrastructure/database/migrations",
        # Routes and CQRS handlers are discovered at runtime by package scanning,
        # so every module must be bundled explicitly.
        "--collect-submodules", "secondme",
        "--collect-submodules", "corewishlib",
        "--collect-submodules", "uvicorn",
        "--collect-all", "webview",
        "--collect-submodules", "pystray",
        "--hidden-import", "PIL.Image",
        "--collect-submodules", "truststore",
        # reading documents (PDF, Word, Excel) and the MCP client (not all of mcp: its CLI needs typer)
        "--collect-submodules", "openpyxl",
        "--collect-submodules", "pypdf",
        "--collect-submodules", "docx",
        "--hidden-import", "mcp.client.stdio",
        "--hidden-import", "mcp.client.streamable_http",
        "--hidden-import", "httpx2",
        "--hidden-import", "anthropic",
        "--hidden-import", "openai",
        "--exclude-module", "pytest",
    ]
    if not args.console:
        pyinstaller_args.append("--windowed")
    if system == "darwin":
        pyinstaller_args += ["--osx-bundle-identifier", "com.secondme.app"]

    PyInstaller.__main__.run(pyinstaller_args)

    dist = ROOT / "dist"
    if system == "windows":
        archive = shutil.make_archive(str(dist / "SecondMe-windows"), "zip", dist, "SecondMe")
    elif system == "darwin":
        archive = shutil.make_archive(str(dist / "SecondMe-macos"), "zip", dist, "SecondMe.app")
    else:
        archive = shutil.make_archive(str(dist / "SecondMe-linux"), "gztar", dist, "SecondMe")
    print(f"\nBuilt: {archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
