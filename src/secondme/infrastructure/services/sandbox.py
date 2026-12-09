"""Code runner + per-person file workspace: the brain writes Python and runs it on your files.

Each person has a workspace folder (SECONDME_HOME/workspace/<workspace>/<user>) holding the files they
upload and the files code creates (charts, cleaned Excel, CSV...). Code runs as a separate Python
process in that folder:
  * time limit (default 120 s), output capped;
  * a minimal environment — none of SecondMe's secrets (keys, tokens, SECRET_KEY) are passed;
  * matplotlib draws off-screen and every figure is saved as a PNG automatically.

This is isolation, not a security sandbox: code can do what your user account can do. That is why
it is on for the desktop app and off on a shared server unless CODE_RUNNER_ENABLED=true, and why
saved tools need the person's approval.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

MAX_UPLOAD = 50 * 1024 * 1024
MAX_OUTPUT = 20_000
ANALYSIS_LIBS = ("pandas", "matplotlib", "openpyxl")

PRELUDE = '''# --- SecondMe: charts are saved as files, never shown in a window ---
import os as _os
_os.environ.setdefault("MPLBACKEND", "Agg")
try:
    import matplotlib as _mpl
    _mpl.use("Agg")
    import matplotlib.pyplot as _plt
    from matplotlib.figure import Figure as _Figure
    _saved = [0]
    _original_savefig = _Figure.savefig

    def _remember_savefig(self, *args, **kwargs):  # the code saved it itself: don't save it twice
        self._secondme_saved = True
        return _original_savefig(self, *args, **kwargs)

    _Figure.savefig = _remember_savefig

    def _save_figures(*_a, **_k):
        for _num in _plt.get_fignums():
            _figure = _plt.figure(_num)
            if not getattr(_figure, "_secondme_saved", False):
                _saved[0] += 1
                _figure.savefig(f"chart_{_saved[0]}.png", dpi=130, bbox_inches="tight")
        _plt.close("all")

    _plt.show = _save_figures
except Exception:
    _save_figures = None
# --- your code ---
'''
EPILOGUE = '''
# --- SecondMe: save figures that were drawn but not shown ---
if _save_figures is not None:
    _save_figures()
'''
TOOL_WRAPPER = '''
# --- SecondMe tool call ---
import json as _json, sys as _sys
_args = _json.loads(open(_sys.argv[1], encoding="utf-8").read())
_result = run(**_args)
print("\\n__SECONDME_RESULT__" + _json.dumps(_result, default=str, ensure_ascii=False))
'''


def safe_name(name: str) -> str:
    name = Path(name or "file").name
    name = re.sub(r"[^\w.\- ()]", "_", name).strip(" .") or "file"
    return name[:120]


class CodeRunner:
    """IFileWorkspace + ICodeRunner adapter."""

    def __init__(self, home_dir: Path, enabled: bool = True, timeout: int = 120):
        self._root = Path(home_dir) / "workspace"
        self.enabled = enabled
        self._timeout = timeout
        self._python: str | None = None

    # -- files ---------------------------------------------------------------------------------

    def folder(self, workspace_id: str, user_id: str) -> Path:
        path = self._root / safe_name(workspace_id or "default") / safe_name(user_id or "me")
        path.mkdir(parents=True, exist_ok=True)
        return path

    def save(self, workspace_id: str, user_id: str, filename: str, data: bytes) -> dict:
        if len(data) > MAX_UPLOAD:
            raise ValueError(f"{filename} is larger than {MAX_UPLOAD // 1024 // 1024} MB")
        folder = self.folder(workspace_id, user_id)
        name = safe_name(filename)
        target, n = folder / name, 1
        while target.exists():
            target = folder / f"{Path(name).stem} ({n}){Path(name).suffix}"
            n += 1
        target.write_bytes(data)
        return self._info(target)

    def list(self, workspace_id: str, user_id: str) -> list[dict]:
        folder = self.folder(workspace_id, user_id)
        files = [p for p in folder.iterdir() if p.is_file() and not p.name.startswith(".")]
        return [self._info(p) for p in sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)]

    def path(self, workspace_id: str, user_id: str, name: str) -> Path:
        folder = self.folder(workspace_id, user_id).resolve()
        target = (folder / safe_name(name)).resolve()
        if target.parent != folder or not target.is_file():
            raise FileNotFoundError(name)
        return target

    def delete(self, workspace_id: str, user_id: str, name: str) -> None:
        self.path(workspace_id, user_id, name).unlink()

    def read_text(self, workspace_id: str, user_id: str, name: str, limit: int = 20_000) -> dict:
        """Text of a document for the model: txt/csv/json/md, PDF, Word, Excel (preview per sheet)."""
        path = self.path(workspace_id, user_id, name)
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(str(path))
            text = "\n\n".join((page.extract_text() or "") for page in reader.pages[:200])
            return {"name": path.name, "pages": len(reader.pages), "text": text[:limit]}
        if suffix == ".docx":
            import docx

            text = "\n".join(p.text for p in docx.Document(str(path)).paragraphs)
            return {"name": path.name, "text": text[:limit]}
        if suffix in (".xlsx", ".xlsm"):
            from openpyxl import load_workbook

            book = load_workbook(str(path), read_only=True, data_only=True)
            sheets = []
            for sheet in book.worksheets[:10]:
                rows = [[("" if v is None else str(v))[:60] for v in row] for row in sheet.iter_rows(max_row=31, values_only=True)]
                sheets.append({"sheet": sheet.title, "rows_total": sheet.max_row, "columns_total": sheet.max_column,
                               "first_rows": rows})
            return {"name": path.name, "sheets": sheets,
                    "note": "Preview only — use run_python with pandas to analyse all rows."}
        data = path.read_bytes()[: limit * 4]
        return {"name": path.name, "text": data.decode("utf-8", errors="replace")[:limit]}

    @staticmethod
    def _info(path: Path) -> dict:
        stat = path.stat()
        kind = "image" if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp") else "file"
        return {"name": path.name, "size": stat.st_size, "modified": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(stat.st_mtime)) + "Z",
                "kind": kind, "url": f"/api/v1/files/download/{path.name}"}

    # -- code -----------------------------------------------------------------------------------

    def python(self) -> str:
        """A Python with pandas / matplotlib / openpyxl (this app's, or one on the PATH)."""
        if self._python:
            return self._python
        candidates = [] if getattr(sys, "frozen", False) else [sys.executable]
        candidates += [c for c in (shutil.which("python"), shutil.which("python3"), shutil.which("py")) if c]
        for candidate in candidates:
            check = f"import {', '.join(ANALYSIS_LIBS)}"
            try:
                import subprocess

                if subprocess.run([candidate, "-c", check], capture_output=True, timeout=60).returncode == 0:
                    self._python = candidate
                    return candidate
            except (OSError, subprocess.SubprocessError):
                continue
        raise RuntimeError("Running code needs Python 3 with pandas, matplotlib and openpyxl: "
                           "pip install pandas matplotlib openpyxl")

    def _env(self, folder: Path) -> dict:
        python_dir = str(Path(self.python()).parent)
        keep = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "LANG", "TZ") if k in os.environ}
        tmp = folder / ".tmp"
        tmp.mkdir(exist_ok=True)
        return {**keep, "PATH": python_dir + os.pathsep + str(Path(python_dir) / "Scripts"), "TEMP": str(tmp), "TMP": str(tmp),
                "MPLBACKEND": "Agg", "MPLCONFIGDIR": str(folder / ".mpl"), "PYTHONIOENCODING": "utf-8",
                "HOME": str(folder), "USERPROFILE": str(folder)}

    async def run(self, code: str, workspace_id: str, user_id: str, args: dict | None = None) -> dict:
        """Run code in the person's folder. With args, the code must define run(**args) (a saved tool)."""
        if not self.enabled:
            raise RuntimeError("Running code is turned off on this server (CODE_RUNNER_ENABLED)")
        folder = self.folder(workspace_id, user_id)
        runs = folder / ".runs"
        runs.mkdir(exist_ok=True)
        stamp = f"{int(time.time() * 1000)}"
        script = runs / f"run_{stamp}.py"
        script.write_text(PRELUDE + code + "\n" + (TOOL_WRAPPER if args is not None else EPILOGUE), encoding="utf-8")
        command = [self.python(), "-I", "-X", "utf8", str(script)]
        if args is not None:
            args_file = runs / f"args_{stamp}.json"
            args_file.write_text(json.dumps(args, ensure_ascii=False), encoding="utf-8")
            command.append(str(args_file))
        before = {p.name: p.stat().st_mtime for p in folder.iterdir() if p.is_file()}
        process = await asyncio.create_subprocess_exec(*command, cwd=str(folder), env=self._env(folder),
                                                       stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        try:
            out, err = await asyncio.wait_for(process.communicate(), timeout=self._timeout)
            timed_out = False
        except TimeoutError:
            process.kill()
            out, err = await process.communicate()
            timed_out = True
        stdout = out.decode("utf-8", errors="replace")
        result = None
        if "__SECONDME_RESULT__" in stdout:
            stdout, _, raw = stdout.rpartition("__SECONDME_RESULT__")
            try:
                result = json.loads(raw.strip())
            except ValueError:
                result = raw.strip()[:MAX_OUTPUT]
        files = [self._info(p) for p in folder.iterdir()
                 if p.is_file() and not p.name.startswith(".") and before.get(p.name) != p.stat().st_mtime]
        return {"ok": process.returncode == 0 and not timed_out,
                "stdout": stdout[-MAX_OUTPUT:], "stderr": err.decode("utf-8", errors="replace")[-6000:],
                "timed_out": timed_out, "files": files, **({"result": result} if args is not None else {})}
