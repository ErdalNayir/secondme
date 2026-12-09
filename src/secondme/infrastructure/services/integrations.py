"""Integrations with Claude Code and VS Code (filesystem + CLI adapter).

  * MCP: registers SecondMe's MCP server (python -m secondme.mcp_server) in
      - Claude Code: `claude mcp add --scope user secondme ...`
      - VS Code:     the user-level mcp.json ("MCP: Open User Configuration")
  * Hooks (Claude Code, optional): SessionStart loads the project's memory into
    the session; UserPromptSubmit logs prompts as work history.
  * Skills: read ~/.claude/skills/*/SKILL.md, write SecondMe skills there.

Every config file is backed up (<file>.secondme-backup) before it is changed.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

from secondme.application.memory.service import parse_frontmatter

SERVER_NAME = "secondme"
HOOK_MARKER = "secondme.hooks"
EXPORT_MARKER = "<!-- managed by SecondMe -->"


class IntegrationService:
    def __init__(self, data_home: Path, claude_home: Path | None = None, vscode_user_dir: Path | None = None,
                 claude_config: Path | None = None):
        self._data_home = Path(data_home)
        self.claude_home = Path(claude_home) if claude_home else Path.home() / ".claude"
        self.claude_config = Path(claude_config) if claude_config else Path.home() / ".claude.json"
        self.vscode_user_dir = Path(vscode_user_dir) if vscode_user_dir else _vscode_user_dir()

    # -- commands ---------------------------------------------------------------

    @property
    def frozen(self) -> bool:
        return bool(getattr(sys, "frozen", False))

    @property
    def python(self) -> str:
        return Path(sys.executable).as_posix()

    def mcp_command(self) -> list[str]:
        return [self.python, "-m", "secondme.mcp_server"]

    def mcp_env(self) -> dict:
        default = Path.home() / ".secondme"
        return {} if self._data_home.resolve() == default.resolve() else {"SECONDME_HOME": self._data_home.as_posix()}

    def hook_command(self, event: str) -> str:
        env = "".join(f"{k}={v} " for k, v in self.mcp_env().items())
        return f'{env}"{self.python}" -m {HOOK_MARKER} {event}'

    # -- status -----------------------------------------------------------------

    def status(self) -> dict:
        claude_cli = shutil.which("claude")
        config = _read_json(self.claude_config)
        settings = _read_json(self.claude_home / "settings.json")
        vscode = _read_json(self.vscode_mcp_path)
        hooks_text = json.dumps(settings.get("hooks", {}))
        return {
            "frozen": self.frozen,
            "mcp_command": self.mcp_command(),
            "mcp_env": self.mcp_env(),
            "claude_code": {
                "cli": claude_cli or "",
                "mcp_registered": SERVER_NAME in (config.get("mcpServers") or {}),
                "hooks_installed": HOOK_MARKER in hooks_text,
                "skills_dir": self.skills_dir.as_posix(),
                "skills_found": len(self.read_claude_skills()),
                "projects_dir": (self.claude_home / "projects").as_posix(),
            },
            "vscode": {
                "mcp_file": self.vscode_mcp_path.as_posix(),
                "mcp_registered": SERVER_NAME in (vscode.get("servers") or {}),
                "snippet": {"servers": {SERVER_NAME: self._vscode_entry()}},
            },
        }

    # -- Claude Code: MCP ---------------------------------------------------------

    def connect_claude_code(self) -> str:
        self._require_python()
        claude = shutil.which("claude")
        if not claude:
            raise RuntimeError("The `claude` command was not found on PATH. Install Claude Code first.")
        subprocess.run([claude, "mcp", "remove", "--scope", "user", SERVER_NAME],
                       capture_output=True, text=True, timeout=60)
        args = [claude, "mcp", "add", "--scope", "user"]
        for key, value in self.mcp_env().items():
            args += ["-e", f"{key}={value}"]
        args += [SERVER_NAME, "--", *self.mcp_command()]
        result = subprocess.run(args, capture_output=True, text=True, timeout=60)
        if result.returncode != 0:
            raise RuntimeError((result.stderr or result.stdout or "claude mcp add failed").strip()[:500])
        return (result.stdout or "registered").strip()[:500]

    def disconnect_claude_code(self) -> str:
        claude = shutil.which("claude")
        if not claude:
            raise RuntimeError("The `claude` command was not found on PATH.")
        result = subprocess.run([claude, "mcp", "remove", "--scope", "user", SERVER_NAME],
                                capture_output=True, text=True, timeout=60)
        return (result.stdout or result.stderr or "removed").strip()[:500]

    # -- Claude Code: hooks -------------------------------------------------------

    def set_hooks(self, enabled: bool) -> dict:
        """Add/remove SecondMe's SessionStart + UserPromptSubmit hooks in ~/.claude/settings.json."""
        if enabled:
            self._require_python()
        path = self.claude_home / "settings.json"
        settings = _read_json(path, strict=True)
        hooks = settings.setdefault("hooks", {})
        for event in ("SessionStart", "UserPromptSubmit"):
            groups = [g for g in hooks.get(event, []) if HOOK_MARKER not in json.dumps(g)]
            if enabled:
                arg = "session-start" if event == "SessionStart" else "prompt"
                groups.append({"hooks": [{"type": "command", "command": self.hook_command(arg), "timeout": 20}]})
            if groups:
                hooks[event] = groups
            else:
                hooks.pop(event, None)
        if not hooks:
            settings.pop("hooks", None)
        _write_json(path, settings)
        return {"enabled": enabled, "file": path.as_posix()}

    # -- VS Code -------------------------------------------------------------------

    @property
    def vscode_mcp_path(self) -> Path:
        return self.vscode_user_dir / "mcp.json"

    def _vscode_entry(self) -> dict:
        entry = {"type": "stdio", "command": self.python, "args": self.mcp_command()[1:]}
        if self.mcp_env():
            entry["env"] = self.mcp_env()
        return entry

    def connect_vscode(self, enabled: bool = True) -> dict:
        if enabled:
            self._require_python()
        data = _read_json(self.vscode_mcp_path, strict=True)
        servers = data.setdefault("servers", {})
        if enabled:
            servers[SERVER_NAME] = self._vscode_entry()
        else:
            servers.pop(SERVER_NAME, None)
        _write_json(self.vscode_mcp_path, data)
        return {"enabled": enabled, "file": self.vscode_mcp_path.as_posix()}

    # -- skills --------------------------------------------------------------------

    @property
    def skills_dir(self) -> Path:
        return self.claude_home / "skills"

    def read_claude_skills(self) -> list[dict]:
        skills = []
        if not self.skills_dir.exists():
            return skills
        # Your own skills, plus skills synced from your Claude account (skills/synced/<account>/<skill>/).
        files = [*self.skills_dir.glob("*/SKILL.md"), *self.skills_dir.glob("synced/*/*/SKILL.md")]
        seen: set[str] = set()
        for file in sorted(files):
            if any(part.startswith(".") for part in file.relative_to(self.skills_dir).parts):
                continue  # staging / temp folders of the sync
            text = file.read_text(encoding="utf-8", errors="ignore")
            if EXPORT_MARKER in text:
                continue  # our own export — SecondMe already has it
            meta, body = parse_frontmatter(text)
            if _proprietary(meta, file.parent):
                continue  # vendor built-ins: not ours to copy into a (shared) knowledge base
            name = meta.get("name") or file.parent.name
            if name.lower() in seen:
                continue
            seen.add(name.lower())
            skills.append({"name": name, "description": meta.get("description", ""),
                           "instructions": body.strip(), "path": file.as_posix(),
                           "synced": "synced" in file.relative_to(self.skills_dir).parts})
        return skills

    def write_claude_skill(self, name: str, description: str, instructions: str) -> str:
        folder = self.skills_dir / (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "skill")
        file = folder / "SKILL.md"
        if file.exists() and EXPORT_MARKER not in file.read_text(encoding="utf-8", errors="ignore"):
            raise FileExistsError(f"{file.as_posix()} exists and was not created by SecondMe — not overwriting it")
        folder.mkdir(parents=True, exist_ok=True)
        safe_description = description.replace('"', "'").replace("\n", " ")
        file.write_text(
            f'---\nname: {folder.name}\ndescription: "{safe_description}"\n---\n{EXPORT_MARKER}\n\n'
            f"# {name}\n\n{instructions.replace('{{input}}', 'the user request')}\n",
            encoding="utf-8",
        )
        return file.as_posix()

    # -- helpers -------------------------------------------------------------------

    def _require_python(self) -> None:
        if self.frozen:
            raise RuntimeError(
                "The packaged app has no console, so it cannot be an MCP server. Install SecondMe with Python "
                "(pip install -e .) and connect from that install — see README › Claude Code & VS Code."
            )


def _proprietary(meta: dict, folder: Path) -> bool:
    if "proprietary" in meta.get("license", "").lower():
        return True
    license_file = folder / "LICENSE.txt"
    try:
        return license_file.exists() and "proprietary" in license_file.read_text(encoding="utf-8", errors="ignore")[:4000].lower()
    except OSError:
        return True


def _vscode_user_dir() -> Path:
    system = platform.system()
    if system == "Windows":
        return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "Code" / "User"
    if system == "Darwin":
        return Path.home() / "Library" / "Application Support" / "Code" / "User"
    return Path.home() / ".config" / "Code" / "User"


def _read_json(path: Path, strict: bool = False) -> dict:
    """Read a JSON config. strict=True (before writing) refuses files it cannot parse,
    e.g. JSON with comments, instead of silently overwriting them."""
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (json.JSONDecodeError, OSError) as exc:
        if strict:
            raise RuntimeError(f"Cannot safely edit {path.as_posix()} ({exc}). Add the entry manually.") from exc
        return {}


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copy2(path, path.with_name(path.name + ".secondme-backup"))
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
