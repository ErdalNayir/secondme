"""Memory use cases (CQRS)."""

from dataclasses import dataclass, field
from typing import ClassVar

from corewishlib.cqrs import Command, Query
from corewishlib.exceptions import NotFoundException
from corewishlib.validation import Validator

from secondme.application.common.paging import paginate
from secondme.application.common.views import resource_view, to_view
from secondme.application.memory.service import MemoryService
from secondme.domain.entities.memory import MEMORY_KINDS


@dataclass(slots=True)
class RememberCommand(Command):
    content: str
    project: str = ""
    kind: str = "fact"
    title: str = ""
    tags: list[str] = field(default_factory=list)
    importance: int = 3
    source: str = "ui"
    external_id: str = ""


class RememberCommandValidator(Validator):
    def __init__(self):
        super().__init__()
        self.rule_for("content", lambda c: c.content).not_empty().max_length(20000)
        self.rule_for("kind", lambda c: c.kind).is_in(MEMORY_KINDS)
        self.rule_for("importance", lambda c: c.importance).between(1, 5)


class RememberHandler:
    def __init__(self, memory: MemoryService):
        self._memory = memory

    async def handle(self, command: RememberCommand) -> dict:
        saved, created = await self._memory.remember(
            command.content, project=command.project, kind=command.kind, title=command.title,
            tags=command.tags, source=command.source, importance=command.importance, external_id=command.external_id,
        )
        return {"memory": to_view(saved), "created": created}


@dataclass(slots=True)
class UpdateMemoryCommand(Command):
    memory_id: str
    changes: dict


class UpdateMemoryHandler:
    def __init__(self, memory: MemoryService):
        self._memory = memory

    async def handle(self, command: UpdateMemoryCommand) -> dict:
        updated = await self._memory.update(command.memory_id, command.changes)
        if updated is None:
            raise NotFoundException("Memory not found")
        return to_view(updated)


@dataclass(slots=True)
class ForgetCommand(Command):
    memory_id: str


class ForgetHandler:
    def __init__(self, memory: MemoryService):
        self._memory = memory

    async def handle(self, command: ForgetCommand) -> bool:
        if not await self._memory.forget(command.memory_id):
            raise NotFoundException("Memory not found")
        return True


@dataclass(slots=True)
class ListMemoriesQuery(Query):
    project: str | None = None  # None = all projects, "" = global only
    kind: str = ""
    q: str = ""
    page: int = 0  # 0 = everything
    page_size: int = 0


class ListMemoriesHandler:
    def __init__(self, memory: MemoryService):
        self._memory = memory

    async def handle(self, query: ListMemoriesQuery) -> dict:
        memories = await self._memory.list(query.project, query.kind, query.q)
        page = paginate(memories, query.page, query.page_size)
        page["items"] = [to_view(m) for m in page["items"]]
        return page


@dataclass(slots=True)
class ListProjectsQuery(Query):
    pass


class ListProjectsHandler:
    def __init__(self, memory: MemoryService):
        self._memory = memory

    async def handle(self, query: ListProjectsQuery) -> list[dict]:
        return [{**p, "updated_at": p["updated_at"].isoformat() + "Z"} for p in await self._memory.projects()]


@dataclass(slots=True)
class ProjectContextQuery(Query):
    project: str
    q: str = ""


class ProjectContextHandler:
    def __init__(self, memory: MemoryService):
        self._memory = memory

    async def handle(self, query: ProjectContextQuery) -> dict:
        context = await self._memory.project_context(query.project, query.q)
        return {
            "project": context["project"],
            "memories": [to_view(m) for m in context["memories"]],
            "related_knowledge": [resource_view(r) for r in context["related_knowledge"]],
            "markdown": render_context(context),
        }


@dataclass(slots=True)
class ImportClaudeMemoriesCommand(Command):
    local_only: ClassVar[bool] = True
    pass


class ImportClaudeMemoriesHandler:
    def __init__(self, memory: MemoryService):
        self._memory = memory

    async def handle(self, command: ImportClaudeMemoriesCommand) -> dict:
        return await self._memory.import_claude_memories()


def render_context(context: dict, max_chars: int = 6000) -> str:
    """The project briefing as Markdown (used by MCP, hooks and the UI)."""
    project = context["project"] or "(no project)"
    lines = [f"# SecondMe memory — {project}"]
    personal = [m for m in context["memories"] if not m.project]
    scoped = [m for m in context["memories"] if m.project]
    if personal:
        lines.append("\n## About the user (applies everywhere)")
        lines += [f"- [{m.kind}] {_one_line(m.content)}" for m in personal]
    if scoped:
        lines.append(f"\n## Project memory: {project}")
        lines += [f"- [{m.kind}{'!' if m.importance >= 4 else ''}] {_one_line(m.content)}" for m in scoped]
    if context["related_knowledge"]:
        lines.append("\n## Related tools/notes the user saved")
        lines += [f"- {r.title}{' — ' + r.url if r.url else ''}: {_one_line(r.summary, 160)}" for r in context["related_knowledge"]]
    if len(lines) == 1:
        lines.append("\nNothing remembered yet for this project. Use the `remember` tool to store decisions and facts.")
    text = "\n".join(lines)
    return text if len(text) <= max_chars else text[: max_chars - 20] + "\n…(truncated)"


def _one_line(text: str, limit: int = 400) -> str:
    flat = " ".join((text or "").split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"
