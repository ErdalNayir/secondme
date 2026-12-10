"""Editor tools: they run inside the person's VS Code, not on the server.

The assistant calls e.g. edit_file -> EditorBridge.call() sends an "editor_tool" event on the live
stream -> the extension does it (shows the diff, asks the person if needed) -> it posts the result
to /code/tool-results/{id} -> EditorBridge.answer() wakes the waiting tool up.
So the files never leave the person's computer, also when SecondMe runs on a shared server.
"""

from __future__ import annotations

import asyncio
from uuid import uuid4

from corewishlib.ai import ToolError, tool
from corewishlib.exceptions import NotFoundException

from secondme.application.common import progress
from secondme.application.common.scope import current_scope


def _owner() -> str:
    scope = current_scope()
    return f"{scope.workspace_id}:{scope.user_id}"


class EditorBridge:
    def __init__(self, timeout: int = 900):
        self._timeout = timeout  # long enough for the person to read a diff and click
        self._pending: dict[str, tuple[str, asyncio.Future]] = {}

    async def call(self, name: str, arguments: dict) -> str:
        """Ask the editor to run a tool and wait for its answer."""
        if not progress.has_sink():
            raise ToolError("No editor is connected")
        call_id = uuid4().hex
        future = asyncio.get_running_loop().create_future()
        self._pending[call_id] = (_owner(), future)
        progress.emit("editor_tool", name, id=call_id, tool=name, arguments=arguments)
        try:
            ok, result = await asyncio.wait_for(future, self._timeout)
        except TimeoutError:
            raise ToolError("The editor did not answer (closed or timed out)") from None
        finally:
            self._pending.pop(call_id, None)
        if not ok:
            raise ToolError(result or f"{name} failed")
        return result

    def answer(self, call_id: str, result: str, is_error: bool = False) -> None:
        """The editor's answer; only the person who started the chat can answer its tools."""
        entry = self._pending.get(call_id)
        if entry is None or entry[0] != _owner() or entry[1].done():
            raise NotFoundException("No tool call is waiting with this id")
        entry[1].set_result((not is_error, result))


def editor_tools(bridge: EditorBridge) -> list:
    """The tools the extension implements (names and arguments must match extension.js)."""

    @tool
    async def list_files(pattern: str = "**/*") -> str:
        """List the project's files (skips .git, node_modules, build folders).

        Args:
            pattern: Glob relative to the project root, e.g. "src/**/*.py".
        """
        return await bridge.call("list_files", {"pattern": pattern})

    @tool
    async def read_file(path: str, start_line: int = 1, end_line: int = 400) -> str:
        """Read a file of the project, with line numbers (unsaved editor changes included).

        Args:
            path: Path relative to the project root.
            start_line: First line (1-based).
            end_line: Last line.
        """
        return await bridge.call("read_file", {"path": path, "start_line": start_line, "end_line": end_line})

    @tool
    async def search(text: str, pattern: str = "**/*") -> str:
        """Find lines containing text across the project (case-insensitive).

        Args:
            text: Text to search for.
            pattern: Glob of the files to search, e.g. "**/*.ts".
        """
        return await bridge.call("search", {"text": text, "pattern": pattern})

    @tool
    async def edit_file(path: str, old_text: str, new_text: str) -> str:
        """Replace one exact occurrence of old_text with new_text. The user sees the diff and may reject it.

        Args:
            path: Path relative to the project root.
            old_text: Exact text to replace (must occur exactly once; read the file first).
            new_text: Replacement text.
        """
        return await bridge.call("edit_file", {"path": path, "old_text": old_text, "new_text": new_text})

    @tool
    async def write_file(path: str, content: str) -> str:
        """Create a file, or overwrite one with its full content. The user sees the diff and may reject it.

        Args:
            path: Path relative to the project root (folders are created).
            content: Complete file content, no placeholders.
        """
        return await bridge.call("write_file", {"path": path, "content": content})

    @tool
    async def run_command(command: str) -> str:
        """Run a shell command in the project root (tests, builds, git status) and return its output.
        The user approves it first.

        Args:
            command: The command line, e.g. "pytest -q" or "npm test".
        """
        return await bridge.call("run_command", {"command": command})

    @tool
    async def get_diagnostics(path: str = "") -> str:
        """The editor's errors and warnings (compiler, linter).

        Args:
            path: One file relative to the project root; empty = the whole project.
        """
        return await bridge.call("get_diagnostics", {"path": path})

    return [list_files, read_file, search, edit_file, write_file, run_command, get_diagnostics]
