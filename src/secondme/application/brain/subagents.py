"""Parallel sub-agents: an agent hands several independent look-up tasks to helpers that work at the
same time and report back (like Claude Code's sub-agents). Used by the brain chat and the coding chat.

Helpers only look (search, read, web): they get no tools that change anything, never start other
agents, and their text is not streamed into the answer. Each one shows up as a live step.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable

from corewishlib.ai import Agent, Tool, ToolError, tool

from secondme.application.common import progress
from secondme.application.common.interfaces import IModelProvider
from secondme.application.common.text import truncate

MAX_SUBAGENTS = 5
SUBAGENT_STEPS = 25

SUBAGENT_PROMPT = """You are a research sub-agent working for another assistant. Do only the task you are given,
using your tools to look things up; never guess. You cannot change anything. Reply with a concise but complete
report of what you found: facts, file paths with line numbers, URLs. Say clearly if you couldn't find something."""


def subagent_tool(models: IModelProvider, tools_for: Callable[[], list[Tool]]) -> Tool:
    """run_subagents: tools_for() gives each helper its (read-only) tools."""

    @tool
    async def run_subagents(tasks: list[str]) -> str:
        """Run up to 5 research sub-agents at the same time, one per task, and get all their reports.
        Use it when a job needs several independent look-ups (different parts of the code, several libraries or
        topics to research on the web, comparing options). Sub-agents can only look, never change anything.

        Args:
            tasks: Independent tasks, each a complete instruction on its own (a sub-agent sees nothing else),
                e.g. "Find where user sessions are created and summarize how they expire".
        """
        tasks = [t.strip() for t in tasks if t and t.strip()][:MAX_SUBAGENTS]
        if not tasks:
            raise ToolError("Give at least one task")

        async def one(index: int, task: str) -> str:
            name = f"Sub-agent {index}"
            progress.emit("tool_start", truncate(task, 160), tool=name)
            agent = Agent(model=models.get_model(None), tools=tools_for(), system_prompt=SUBAGENT_PROMPT,
                          max_iterations=max(models.max_iterations, SUBAGENT_STEPS), name=name)
            try:
                with progress.streaming(False):  # only the main answer is written live
                    result = await agent.run(task)
                report, ok = result.output or "(no report)", True
            except Exception as exc:  # one failing helper must not lose the others' work
                report, ok = f"[failed] {type(exc).__name__}: {str(exc)[:300]}", False
            progress.emit("tool_done", "" if ok else report, tool=name, ok=ok)
            return f"## {name}: {task}\n{report}"

        reports = await asyncio.gather(*(one(i, t) for i, t in enumerate(tasks, 1)))
        return truncate("\n\n".join(reports), 40000)

    return run_subagents
