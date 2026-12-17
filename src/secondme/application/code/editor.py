"""Editor tools: they run inside the person's VS Code, not on the server.

The assistant calls e.g. edit_file -> EditorBridge.call() sends an "editor_tool" event on the live
stream -> the extension does it (shows the diff, asks the person if needed) -> it posts the result
to /code/tool-results/{id} -> EditorBridge.answer() wakes the waiting tool up.
So the files never leave the person's computer, also when SecondMe runs on a shared server.
"""

from __future__ import annotations

import asyncio
import base64
from uuid import uuid4

from corewishlib.ai import ToolError, tool
from corewishlib.exceptions import NotFoundException

from secondme.application.common import progress
from secondme.application.common.interfaces import IImageGenerator
from secondme.application.common.model_options import image_type
from secondme.application.common.scope import current_scope

# Tools that change the project: taken away in plan mode.
CHANGING_TOOLS = {"edit_file", "write_file", "delete_file", "rename_file", "run_command", "stop_command", "create_image"}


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
    async def delete_file(path: str) -> str:
        """Delete a file or folder of the project (it goes to the recycle bin). The user approves it first.

        Args:
            path: Path relative to the project root.
        """
        return await bridge.call("delete_file", {"path": path})

    @tool
    async def rename_file(path: str, new_path: str) -> str:
        """Rename or move a file or folder inside the project (open editors follow it). The user approves it first.

        Args:
            path: Current path relative to the project root.
            new_path: New path relative to the project root (folders are created).
        """
        return await bridge.call("rename_file", {"path": path, "new_path": new_path})

    @tool
    async def run_command(command: str, background: bool = False) -> str:
        """Run a shell command in the project root (tests, builds, git, docker) and return its output.
        The user approves it first. Long jobs (docker build / push, big builds, servers): background=true returns
        a job id at once; check it with command_output and keep working meanwhile.

        Args:
            command: The command line, e.g. "pytest -q" or "docker build -t app ."
            background: Run it in the background and return a job id instead of waiting.
        """
        return await bridge.call("run_command", {"command": command, "background": background})

    @tool
    async def command_output(job_id: str, wait_seconds: int = 0) -> str:
        """The output so far of a background command, and whether it finished (with its exit code).

        Args:
            job_id: The id run_command returned.
            wait_seconds: Wait up to this many seconds (max 120) for it to finish before answering.
        """
        return await bridge.call("command_output", {"job_id": job_id, "wait_seconds": max(0, min(wait_seconds, 120))})

    @tool
    async def stop_command(job_id: str) -> str:
        """Stop a background command.

        Args:
            job_id: The id run_command returned.
        """
        return await bridge.call("stop_command", {"job_id": job_id})

    @tool
    async def get_diagnostics(path: str = "") -> str:
        """The editor's errors and warnings (compiler, linter).

        Args:
            path: One file relative to the project root; empty = the whole project.
        """
        return await bridge.call("get_diagnostics", {"path": path})

    return [list_files, read_file, search, edit_file, write_file, delete_file, rename_file, run_command, command_output,
            stop_command, get_diagnostics]


def image_tool(bridge: EditorBridge, images: IImageGenerator | None):
    """create_image: the server's image model draws the picture, the editor shows it and saves it in the project."""

    @tool
    async def create_image(prompt: str, path: str, size: str = "1024x1024") -> str:
        """Create a new picture (logo, icon, illustration, placeholder or background image) and save it in the
        project. The user sees it in the chat and may reject it.

        Args:
            prompt: A detailed description: subject, style, colours, composition, text to show (if any).
            path: Where to save it, relative to the project root, e.g. "assets/logo.png" (the extension of the
                picture's real type is used).
            size: "1024x1024" (square), "1536x1024" (landscape) or "1024x1536" (portrait).
        """
        if images is None or not images.available():
            raise ToolError("No image model is set: the user can choose one in SecondMe > Settings > Image model")
        progress.emit("tool_start", path, tool="create_image")  # drawing takes a while: show it
        try:
            data = await images.generate(prompt, size)
        except RuntimeError as exc:
            progress.emit("tool_done", str(exc), tool="create_image", ok=False)
            raise ToolError(str(exc)) from exc
        progress.emit("tool_done", "", tool="create_image", ok=True)
        media_type, extension = image_type(data)
        stem = path.rsplit(".", 1)[0] if "." in path.rsplit("/", 1)[-1] else path
        return await bridge.call("save_image", {"path": stem + extension, "media_type": media_type, "prompt": prompt,
                                                "data": base64.b64encode(data).decode()})

    return create_image
