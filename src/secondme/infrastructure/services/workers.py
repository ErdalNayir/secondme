"""Workers — agents that actually change a project folder.

  coder        SecondMe's own coding agent (corewishlib Agent + file tools), on ANY
               provider: Claude, OpenAI, or an OpenAI-compatible server such as vLLM,
               Ollama or LM Studio. File access is locked to the project folder.
  claude-code  Claude Code CLI in headless mode (`claude -p`) inside the folder. Uses your
               Claude Code login, or an Anthropic-compatible provider (base URL + key).
  cli          Any coding CLI from a command template, e.g.
               aider --yes-always --model openai/{model} --openai-api-base {base_url} --message {task}

Every run snapshots the folder before and after, so the result lists changed files.
Shell commands are off unless the worker has allow_commands enabled.
"""

from __future__ import annotations

import asyncio
import fnmatch
import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path

from corewishlib.ai import Agent, ToolError, tool

from secondme.application.common.interfaces import IModelProvider, IWorkerRunner, WorkerResult
from secondme.application.common.text import truncate
from secondme.domain.entities import AgentProfile

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".idea", ".next", "target",
             ".mypy_cache", ".pytest_cache", ".ruff_cache", ".gradle", "bin", "obj"}
MAX_FILES = 20000

CODER_RULES = """You are a coding worker inside SecondMe. You work ONLY inside the project folder through your tools.
- Look before you change: list_files and read_file the relevant files first.
- Make focused, complete changes: write_file for new files, edit_file for precise edits to existing ones,
  delete_file / rename_file to remove or move files.
- Follow the project's existing conventions and the memory briefing you were given.
- When finished, reply with a short summary: what you changed (file by file) and anything left to do."""


def resolve_workdir(path: str, create: bool = True) -> Path:
    """Validate a project folder: must be a real project dir, never a drive root, home or system dir."""
    if not path or not path.strip():
        raise ValueError("No project folder given")
    folder = Path(path.strip().strip('"')).expanduser().resolve()
    blocked = {Path(folder.anchor), Path.home().resolve()}
    windir = os.environ.get("WINDIR")
    if folder in blocked or (windir and folder.is_relative_to(Path(windir).resolve())):
        raise ValueError(f"Refusing to work directly in {folder} — pick a project folder")
    if not folder.exists():
        if not create:
            raise ValueError(f"Folder does not exist: {folder}")
        folder.mkdir(parents=True)  # a new project: create it (and missing parents)
    if not folder.is_dir():
        raise ValueError(f"Not a folder: {folder}")
    return folder


def snapshot(folder: Path) -> dict[str, tuple[float, int]]:
    files: dict[str, tuple[float, int]] = {}
    for root, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in names:
            path = Path(root) / name
            try:
                stat = path.stat()
            except OSError:
                continue
            files[path.relative_to(folder).as_posix()] = (stat.st_mtime, stat.st_size)
            if len(files) >= MAX_FILES:
                return files
    return files


def changed_files(before: dict, after: dict) -> list[str]:
    changed = [f"+ {p}" for p in after if p not in before]
    changed += [f"~ {p}" for p in after if p in before and after[p] != before[p]]
    changed += [f"- {p}" for p in before if p not in after]
    return sorted(changed, key=lambda s: s[2:])


class WorkerRunner(IWorkerRunner):
    def __init__(self, models: IModelProvider, claude_command: list[str] | None = None, is_server: bool = False,
                 projects_dir: Path | None = None):
        self._models = models
        self._is_server = is_server
        self._projects_dir = projects_dir or Path.home() / "SecondMe Projects"  # teams' default folders
        # How to launch Claude Code (overridable, e.g. in tests): default = `claude` on PATH.
        self._claude_command = claude_command

    def label(self, profile: AgentProfile) -> str:
        model = self._models.label(profile.provider_id or None)
        if profile.worker == "claude-code":
            config = self._models.provider_config(profile.provider_id) if profile.provider_id else None
            return f"Claude Code · {config['model']}" if config else "Claude Code"
        if profile.worker == "cli":
            try:
                exe = Path(shlex.split(profile.worker_config.get("command") or "cli")[0]).stem
            except ValueError:
                exe = "cli"
            return f"{exe} · {model}"
        return f"coder · {model}"

    async def run(self, profile: AgentProfile, instruction: str, workdir: str) -> WorkerResult:
        label = self.label(profile)
        try:
            folder = resolve_workdir(workdir)
        except ValueError as exc:
            return WorkerResult(ok=False, output=f"Worker skipped: {exc}", label=label)
        before = snapshot(folder)
        try:
            if profile.worker == "claude-code":
                ok, output = await self._claude_code(profile, instruction, folder)
            elif profile.worker == "cli":
                ok, output = await self._cli(profile, instruction, folder)
            else:
                ok, output = await self._coder(profile, instruction, folder)
        except Exception as exc:  # a worker failure must not kill the whole team run
            ok, output = False, f"{type(exc).__name__}: {exc}"
        return WorkerResult(ok=ok, output=output, files=changed_files(before, snapshot(folder)), label=label)

    # -- project folder access for the other team members --------------------------

    def default_workdir(self, name: str) -> str:
        if self._is_server:  # the server's disk is nobody's project folder
            return ""
        slug = "".join(c if c.isalnum() or c in "-_" else "-" for c in name.strip()).strip("-") or "team"
        return str(self._projects_dir / slug)

    def folder_tools(self, workdir: str) -> list:
        return coder_tools(resolve_workdir(workdir))

    def snapshot(self, workdir: str) -> dict:
        return snapshot(resolve_workdir(workdir))

    def changed_files(self, before: dict, after: dict) -> list[str]:
        return changed_files(before, after)

    # -- built-in coder ------------------------------------------------------------

    async def _coder(self, profile: AgentProfile, instruction: str, folder: Path) -> tuple[bool, str]:
        config = profile.worker_config or {}
        system = "\n\n".join(filter(None, [
            f"You are {profile.name}, {profile.role}.", profile.system_prompt, CODER_RULES,
            f"Project folder: {folder}",
        ]))
        agent = Agent(
            model=self._models.get_model(profile.provider_id or None),
            tools=coder_tools(folder, allow_commands=bool(config.get("allow_commands")),
                              timeout=int(config.get("timeout") or 180)),
            system_prompt=system, max_iterations=int(config.get("max_steps") or 40), name=profile.name,
        )
        result = await agent.run(instruction)
        return result.completed, result.output or "(no summary)"

    # -- Claude Code ---------------------------------------------------------------

    async def _claude_code(self, profile: AgentProfile, instruction: str, folder: Path) -> tuple[bool, str]:
        command = self._claude_command or ([shutil.which("claude")] if shutil.which("claude") else None)
        if not command:
            return False, "Claude Code (`claude`) is not installed or not on PATH."
        config = profile.worker_config or {}
        args = [*command, "-p", "--output-format", "json", "--permission-mode", "acceptEdits"]
        if config.get("allow_commands"):
            args += ["--allowedTools", "Bash"]
        role = "\n".join(filter(None, [f"You are {profile.name}, {profile.role}.", profile.system_prompt]))
        args += ["--append-system-prompt", role]
        env = dict(os.environ)
        provider = self._models.provider_config(profile.provider_id) if profile.provider_id else None
        if provider:
            if provider.get("type") != "anthropic":
                return False, "A Claude Code worker needs an Anthropic-compatible provider (or none = your Claude Code login)."
            args += ["--model", provider["model"]]
            if provider.get("base_url"):
                env["ANTHROPIC_BASE_URL"] = provider["base_url"]
            if provider.get("api_key"):
                env["ANTHROPIC_API_KEY"] = env["ANTHROPIC_AUTH_TOKEN"] = provider["api_key"]
        code, out = await _run(args, folder, env, instruction, int(config.get("timeout") or 900))
        try:
            data = json.loads(out.strip().splitlines()[-1])
            return not data.get("is_error") and code == 0, str(data.get("result") or "(no result)")
        except (json.JSONDecodeError, IndexError):
            return code == 0, truncate(out, 6000) or f"exit code {code}"

    # -- generic CLI ---------------------------------------------------------------

    async def _cli(self, profile: AgentProfile, instruction: str, folder: Path) -> tuple[bool, str]:
        config = profile.worker_config or {}
        template = (config.get("command") or "").strip()
        if not template:
            return False, "This CLI worker has no command template."
        provider = (self._models.provider_config(profile.provider_id) if profile.provider_id else None) or {}
        values = {"task": instruction, "model": provider.get("model", ""), "base_url": provider.get("base_url", ""),
                  "api_key": provider.get("api_key", "") or "none", "workdir": str(folder)}
        args = [_fill(token, values) for token in shlex.split(template)]
        exe = shutil.which(args[0]) or args[0]
        env = dict(os.environ)
        if provider.get("type") == "openai":
            env.update({k: v for k, v in {"OPENAI_API_KEY": provider.get("api_key"), "OPENAI_BASE_URL": provider.get("base_url"),
                                         "OPENAI_API_BASE": provider.get("base_url")}.items() if v})
        elif provider.get("type") == "anthropic":
            env.update({k: v for k, v in {"ANTHROPIC_API_KEY": provider.get("api_key"),
                                         "ANTHROPIC_BASE_URL": provider.get("base_url")}.items() if v})
        code, out = await _run([exe, *args[1:]], folder, env, None, int(config.get("timeout") or 900))
        return code == 0, truncate(out, 6000) or f"exit code {code}"


def _fill(token: str, values: dict) -> str:
    for key, value in values.items():
        token = token.replace("{" + key + "}", value)
    return token


async def _run(args: list[str], cwd: Path, env: dict, stdin: str | None, timeout: int) -> tuple[int, str]:
    """Run a process in a worker thread (works on every event loop, incl. Windows selector loops)."""
    def call() -> tuple[int, str]:
        try:
            done = subprocess.run(args, cwd=cwd, env=env, input=stdin, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=timeout)
            return done.returncode, (done.stdout or "") + (("\n" + done.stderr) if done.stderr.strip() else "")
        except subprocess.TimeoutExpired:
            return 124, f"Timed out after {timeout}s"
        except FileNotFoundError as exc:
            return 127, f"Command not found: {exc.filename}"

    return await asyncio.to_thread(call)


# ---------------------------------------------------------------------------
# File tools for the built-in coder (sandboxed to the project folder)
# ---------------------------------------------------------------------------

def coder_tools(folder: Path, allow_commands: bool = False, timeout: int = 180) -> list:
    root = folder.resolve()

    def inside(path: str) -> Path:
        target = (root / path).resolve()
        if not target.is_relative_to(root):
            raise ToolError(f"{path!r} is outside the project folder")
        return target

    @tool
    def list_files(path: str = ".", pattern: str = "*") -> list[str]:
        """List files under a folder of the project (recursive, skips .git/node_modules/venv/build).

        Args:
            path: Folder relative to the project root.
            pattern: Glob on file names, e.g. "*.py".
        """
        base = inside(path)
        found = []
        for current, dirs, names in os.walk(base):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for name in sorted(names):
                if fnmatch.fnmatch(name, pattern):
                    found.append((Path(current) / name).relative_to(root).as_posix())
                if len(found) >= 400:
                    return found + ["… (truncated)"]
        return found

    @tool
    def read_file(path: str, start_line: int = 1, end_line: int = 400) -> str:
        """Read a text file (with line numbers).

        Args:
            path: File path relative to the project root.
            start_line: First line (1-based).
            end_line: Last line.
        """
        target = inside(path)
        if not target.is_file():
            raise ToolError(f"No such file: {path}")
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
        chunk = lines[max(start_line, 1) - 1:end_line]
        body = "\n".join(f"{i:>5}  {line}" for i, line in enumerate(chunk, start=max(start_line, 1)))
        return body + (f"\n… {len(lines) - end_line} more lines" if len(lines) > end_line else "")

    @tool
    def write_file(path: str, content: str) -> str:
        """Create or overwrite a file with the full content.

        Args:
            path: File path relative to the project root (folders are created).
            content: Complete file content.
        """
        target = inside(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"wrote {path} ({len(content)} chars)"

    @tool
    def edit_file(path: str, old_text: str, new_text: str) -> str:
        """Replace one exact occurrence of old_text with new_text in a file.

        Args:
            path: File path relative to the project root.
            old_text: Exact text to replace (must occur exactly once).
            new_text: Replacement text.
        """
        target = inside(path)
        if not target.is_file():
            raise ToolError(f"No such file: {path}")
        text = target.read_text(encoding="utf-8", errors="replace")
        count = text.count(old_text)
        if count != 1:
            raise ToolError(f"old_text occurs {count} times in {path}; it must occur exactly once")
        target.write_text(text.replace(old_text, new_text), encoding="utf-8")
        return f"edited {path}"

    @tool
    def search_files(text: str, pattern: str = "*") -> list[str]:
        """Find lines containing text across project files.

        Args:
            text: Text to search for (case-insensitive).
            pattern: Glob on file names, e.g. "*.ts".
        """
        hits, needle = [], text.lower()
        for current, dirs, names in os.walk(root):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for name in names:
                if not fnmatch.fnmatch(name, pattern):
                    continue
                file = Path(current) / name
                try:
                    for number, line in enumerate(file.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                        if needle in line.lower():
                            hits.append(f"{file.relative_to(root).as_posix()}:{number}: {line.strip()[:200]}")
                            if len(hits) >= 100:
                                return hits
                except OSError:
                    continue
        return hits

    @tool
    def delete_file(path: str) -> str:
        """Delete a file or folder of the project.

        Args:
            path: File or folder path relative to the project root.
        """
        target = inside(path)
        if target == root:
            raise ToolError("Refusing to delete the project folder itself")
        if not target.exists():
            raise ToolError(f"No such file or folder: {path}")
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
        return f"deleted {path}"

    @tool
    def rename_file(path: str, new_path: str) -> str:
        """Rename or move a file or folder inside the project.

        Args:
            path: Current path relative to the project root.
            new_path: New path relative to the project root (folders are created).
        """
        source, target = inside(path), inside(new_path)
        if source == root or not source.exists():
            raise ToolError(f"No such file or folder: {path}")
        if target.exists():
            raise ToolError(f"{new_path} already exists")
        target.parent.mkdir(parents=True, exist_ok=True)
        source.rename(target)
        return f"moved {path} -> {new_path}"

    tools = [list_files, read_file, write_file, edit_file, search_files, delete_file, rename_file]
    if allow_commands:
        @tool
        async def run_command(command: str) -> str:
            """Run a shell command in the project folder (tests, installs, builds) and return its output.

            Args:
                command: The command line, e.g. "pytest -q" or "npm test".
            """
            def call():
                try:
                    done = subprocess.run(command, shell=True, cwd=root, capture_output=True, text=True,
                                          encoding="utf-8", errors="replace", timeout=timeout)
                    return f"exit {done.returncode}\n{truncate((done.stdout or '') + (done.stderr or ''), 6000)}"
                except subprocess.TimeoutExpired:
                    return f"timed out after {timeout}s"
            return await asyncio.to_thread(call)

        tools.append(run_command)
    return tools
