"""SecondMe runner — executes worker agents (built-in coder, Claude Code, CLI tools) on YOUR computer.

    secondme-client runner                          # name = this computer's name
    secondme-client runner --root C:/code --root D:/work

It long-polls the server for tasks that YOU started (never anyone else's), works only in
folders under the allowed roots (default: your home folder), and sends back the result
and the list of changed files. The built-in coder's model calls go through the server's
LLM proxy, so workspace API keys never reach this machine.
"""

from __future__ import annotations

import asyncio
import platform
import threading
import time
from collections.abc import Callable
from pathlib import Path

from loguru import logger

from secondme.application.common.llm_wire import message_to_wire, response_from_wire, tool_to_wire
from secondme.domain.entities import AgentProfile


class RemoteChatModel:
    """corewishlib ChatModel that runs on the server (POST /llm/complete)."""

    def __init__(self, api, provider_id: str):
        self._api = api
        self._provider_id = provider_id

    async def complete(self, messages, tools=(), system=None):
        body = {"provider_id": self._provider_id, "messages": [message_to_wire(m) for m in messages],
                "tools": [tool_to_wire(t) for t in tools], "system": system}
        data = await asyncio.to_thread(self._api.post, "/llm/complete", body)
        return response_from_wire(data)


class RemoteModels:
    """The bits of IModelProvider a WorkerRunner needs, backed by the task + the LLM proxy."""

    def __init__(self, api, task: dict):
        self._api = api
        self._task = task

    def get_model(self, provider_id=None):
        return RemoteChatModel(self._api, provider_id or "")

    def provider_config(self, provider_id):
        return self._task.get("provider")

    def label(self, provider_id=None):
        return self._task.get("label", "")


def allowed(workdir: str, roots: list[Path]) -> bool:
    try:
        target = Path(workdir).expanduser().resolve()
    except (OSError, ValueError):
        return False
    return any(target != root and target.is_relative_to(root) for root in roots)


def run_git_task(api, task: dict, roots: list[Path]) -> dict:
    """git clone/pull/commit/push... in an allowed folder; asks the server for the credential
    only for the remote this repo really points at, and only while the task runs."""
    from secondme.application.connectors.service import run_git_op
    from secondme.infrastructure.connectors.git import GitRunner

    git = dict(task["git"])
    if not allowed(git.get("folder", ""), roots):
        return {"ok": False, "output": f"Refused: {git.get('folder')!r} is outside this runner's allowed folders "
                                       f"({', '.join(str(r) for r in roots)}). Restart it with --root.", "files": []}
    runner = GitRunner("https")
    git["auth"] = None
    if git["op"] in ("clone", "pull", "push"):
        remote = git.get("url", "") if git["op"] == "clone" else runner.remote_url(git["folder"])
        if remote:
            scoped = api.for_workspace(task.get("workspace_id", ""))
            git["auth"] = scoped.post(f"/runners/tasks/{task['id']}/git-auth", {"url": remote})
    result = run_git_op(runner, git)
    return {"ok": result["ok"], "output": result.get("error") or result.get("output", "") or "done", "files": [],
            "label": f"git {git['op']}", "data": {k: v for k, v in result.items() if k != "ok"}}


def run_task(api, task: dict, roots: list[Path]) -> dict:
    from secondme.infrastructure.services.workers import WorkerRunner

    if task.get("git"):
        return run_git_task(api, task, roots)
    workdir = task.get("workdir") or ""
    if not allowed(workdir, roots):
        return {"ok": False, "output": f"Refused: {workdir!r} is outside this runner's allowed folders "
                                       f"({', '.join(str(r) for r in roots)}). Restart it with --root.", "files": []}
    fields = AgentProfile.__dataclass_fields__
    profile = AgentProfile(**{k: v for k, v in task["profile"].items() if k in fields})
    scoped = api.for_workspace(task.get("workspace_id", ""))
    result = asyncio.run(WorkerRunner(RemoteModels(scoped, task)).run(profile, task["instruction"], workdir))
    return {"ok": result.ok, "output": result.output, "files": result.files, "label": result.label}


def run(api, name: str, roots: list[Path], once: bool = False, stop: threading.Event | None = None,
        on_online: Callable[[dict], None] | None = None) -> int:
    """Serve tasks until Ctrl+C, or until *stop* is set (the desktop app's background runner)."""
    runner = api.post("/runners/register", {"name": name, "platform": f"{platform.system()} {platform.release()}"})
    print(f"Runner '{runner['name']}' online. Allowed folders: {', '.join(str(r) for r in roots)}. Ctrl+C to stop.")
    if on_online is not None:
        on_online(runner)
    while not (stop is not None and stop.is_set()):
        try:
            task = api.get(f"/runners/{runner['id']}/next", wait=20)
        except KeyboardInterrupt:
            return 0
        except Exception as exc:
            logger.warning(f"Server unreachable ({exc}); retrying in 5s")
            if stop is not None:
                stop.wait(5)
            else:
                time.sleep(5)
            continue
        if task:
            print(f"→ {task['title']}  [{task.get('workdir')}]")
            try:
                result = run_task(api, task, roots)
            except Exception as exc:  # report, keep serving
                result = {"ok": False, "output": f"{type(exc).__name__}: {exc}", "files": []}
            api.post(f"/runners/tasks/{task['id']}/result", result)
            print(f"  {'done' if result['ok'] else 'failed'} · {len(result.get('files') or [])} file(s) changed")
        if once:
            return 0
    return 0
