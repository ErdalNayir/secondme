"""MemoryService — long-term memory shared by the UI, chat, Claude Code and VS Code.

  remember()        saves a memory; near-duplicates in the same project are merged
                    instead of piling up.
  recall()          ranks memories by keyword match, importance, recency and use.
  project_context() the briefing an assistant should read at the start of a session:
                    critical + global preferences + the project's best memories +
                    related saved knowledge.
  import_claude_memories()  reads Claude Code's own memory files
                    (~/.claude/projects/<project>/memory/*.md).
"""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

from corewishlib.utils import utc_now_naive

from secondme.application.activity.log import ActivityLog
from secondme.application.common.text import heuristic_tags, normalize_tags, tokenize, truncate
from secondme.application.knowledge.service import KnowledgeService
from secondme.domain.entities import Memory
from secondme.domain.entities.memory import MEMORY_KINDS
from secondme.domain.repositories import MemoryRepository

# Kinds that describe *you*, not one project: always part of the context.
PERSONAL_KINDS = {"preference", "feedback", "user"}
_STOP = set("the a an and or to of in on for with is are was be it this that i you we my our".split())


def project_name(path_or_name: str) -> str:
    """'C:\\code\\MyRepo' -> 'MyRepo'; a plain name is kept."""
    value = (path_or_name or "").strip().rstrip("/\\")
    return re.split(r"[/\\]", value)[-1] if value else ""


class MemoryService:
    def __init__(self, memories: MemoryRepository, knowledge: KnowledgeService, activity: ActivityLog, semantic=None):
        self.semantic = semantic
        self._memories = memories
        self._knowledge = knowledge
        self._activity = activity

    # -- write ----------------------------------------------------------------

    async def remember(
        self, content: str, project: str = "", kind: str = "fact", title: str = "", tags: list[str] | None = None,
        source: str = "ui", importance: int = 3, external_id: str = "",
    ) -> tuple[Memory, bool]:
        """Save a memory. Returns (memory, created). Near-duplicates are merged."""
        content = content.strip()
        if not content:
            raise ValueError("content is empty")
        project = project_name(project)
        kind = kind if kind in MEMORY_KINDS else "fact"
        importance = max(1, min(int(importance or 3), 5))
        tags = normalize_tags((tags or []) + heuristic_tags(title, content, limit=4))

        duplicate = await self._find_duplicate(content, project, external_id)
        if duplicate:
            duplicate.content = content if len(content) >= len(duplicate.content) or external_id else duplicate.content
            duplicate.title = title or duplicate.title
            duplicate.tags = normalize_tags(duplicate.tags + tags)
            duplicate.importance = max(duplicate.importance, importance)
            duplicate.kind = kind if kind != "fact" else duplicate.kind
            duplicate.updated_at = utc_now_naive()
            await self._memories.update(duplicate)
            await self._index(duplicate)
            return duplicate, False

        memory = Memory(
            id=str(uuid4()), content=truncate(content, 20000), project=project, kind=kind,
            title=truncate(title or content.split("\n")[0], 120), tags=tags, source=source,
            importance=importance, external_id=external_id,
        )
        await self._memories.add(memory)
        await self._index(memory)
        await self._activity.record("memory_saved", memory.title, memory_id=memory.id, project=project, source=source)
        return memory, True

    async def update(self, memory_id: str, changes: dict) -> Memory | None:
        memory = await self._memories.get_by_id(memory_id)
        if memory is None:
            return None
        for key in ("content", "title", "kind", "importance", "project"):
            if changes.get(key) is not None:
                setattr(memory, key, project_name(changes[key]) if key == "project" else changes[key])
        if changes.get("tags") is not None:
            memory.tags = normalize_tags(changes["tags"])
        memory.updated_at = utc_now_naive()
        await self._memories.update(memory)
        await self._index(memory)
        return memory

    async def _index(self, memory: Memory) -> None:
        if self.semantic is not None:
            from secondme.application.knowledge.semantic import memory_text

            await self.semantic.index("memory", memory.id, memory_text(memory))

    async def forget(self, memory_id: str) -> bool:
        return await self._memories.delete(memory_id)

    async def _find_duplicate(self, content: str, project: str, external_id: str) -> Memory | None:
        if external_id:
            found = await self._memories.get_by_external_id(external_id)
            if found:
                return found
        words = _words(content)
        if not words:
            return None
        for memory in await self._memories.list_for(project):
            other = _words(memory.content)
            if other and len(words & other) / len(words | other) >= 0.8:
                return memory
        return None

    # -- read -----------------------------------------------------------------

    async def list(self, project: str | None = None, kind: str = "", query: str = "") -> list[Memory]:
        if query:
            return [m for m, _ in await self._rank(query, project, limit=500, mark_used=False)]
        return await self._memories.list_for(project, kind or None)

    async def recall(self, query: str = "", project: str = "", limit: int = 8, include_global: bool = True) -> list[Memory]:
        """Best memories for *query* in *project* (plus global ones)."""
        project = project_name(project)
        scope = None if not project else project
        ranked = await self._rank(query, scope, limit=limit, include_global=include_global and bool(project))
        return [m for m, _ in ranked]

    async def _rank(self, query: str, project: str | None, limit: int, include_global: bool = False,
                    mark_used: bool = True) -> list[tuple[Memory, float]]:
        candidates = await self._memories.list_for(project)
        if include_global and project:
            candidates += [m for m in await self._memories.list_for("") if m not in candidates]
        terms = [t for t in tokenize(query) if t not in _STOP and len(t) > 1]
        meaning = await self.semantic.scores("memory", query, limit=60) if (self.semantic and terms) else {}
        now = utc_now_naive()
        scored = []
        for memory in candidates:
            text, title, tags = memory.content.lower(), memory.title.lower(), " ".join(memory.tags)
            match = sum(3 * (t in title) + 3 * (t in tags) + (t in text) for t in terms) + meaning.get(memory.id, 0.0) * 8
            if terms and match == 0:
                continue
            age_days = max((now - memory.updated_at).days, 0)
            score = match + memory.importance * 0.6 + max(0.0, 2 - age_days / 30) + min(memory.use_count, 10) * 0.1
            if project and memory.project == project:
                score += 1
            scored.append((memory, score))
        scored.sort(key=lambda pair: pair[1], reverse=True)
        top = scored[:limit]
        if mark_used and query:
            for memory, _ in top:
                memory.use_count += 1
                memory.last_used_at = now
                await self._memories.update(memory)
        return top

    async def project_context(self, project: str, query: str = "", max_memories: int = 15) -> dict:
        """Everything an assistant should know when starting work on *project*."""
        project = project_name(project)
        everything = await self._memories.list_for(None)
        personal = [m for m in everything if m.project == "" and (m.kind in PERSONAL_KINDS or m.importance >= 4)]
        critical = [m for m in everything if m.project == project and m.importance >= 4] if project else []
        ranked = [m for m, _ in await self._rank(query, project or None, limit=max_memories, mark_used=False)] \
            if project else []
        chosen: list[Memory] = []
        for memory in personal + critical + ranked:
            if memory not in chosen:
                chosen.append(memory)
        knowledge_query = " ".join(filter(None, [project, query]))
        related = [r for r, _ in await self._knowledge.search(knowledge_query, limit=5)] if knowledge_query else []
        return {
            "project": project,
            "memories": chosen[: max_memories + len(personal)],
            "related_knowledge": related,
        }

    async def projects(self) -> list[dict]:
        summary: dict[str, dict] = {}
        for memory in await self._memories.list_for(None):
            entry = summary.setdefault(memory.project, {"project": memory.project, "count": 0, "updated_at": memory.updated_at})
            entry["count"] += 1
            entry["updated_at"] = max(entry["updated_at"], memory.updated_at)
        return sorted(summary.values(), key=lambda e: e["updated_at"], reverse=True)

    async def stale(self, days: int = 90) -> list[Memory]:
        """Never recalled and untouched for a long time — candidates to review."""
        cutoff = utc_now_naive() - timedelta(days=days)
        return [m for m in await self._memories.list_for(None) if m.use_count == 0 and m.updated_at < cutoff]

    # -- Claude Code import -----------------------------------------------------

    async def import_claude_memories(self, projects_dir: Path | None = None) -> dict:
        """Import ~/.claude/projects/*/memory/*.md (re-import updates, never duplicates)."""
        root = Path(projects_dir) if projects_dir else Path.home() / ".claude" / "projects"
        imported = updated = 0
        projects: set[str] = set()
        if not root.exists():
            return {"imported": 0, "updated": 0, "projects": []}
        for memory_dir in root.glob("*/memory"):
            project = decode_claude_project(memory_dir.parent.name)
            for file in sorted(memory_dir.glob("*.md")):
                if file.name.upper() == "MEMORY.MD":
                    continue  # the index, not a memory
                meta, body = parse_frontmatter(file.read_text(encoding="utf-8", errors="ignore"))
                if not body.strip():
                    continue
                kind = (meta.get("type") or "fact").lower()
                personal = kind in PERSONAL_KINDS
                _, created = await self.remember(
                    body, project="" if personal else project, kind=kind,
                    title=meta.get("description") or meta.get("name") or file.stem,
                    tags=[meta.get("name", "")], source="claude-code-import",
                    importance=4 if personal else 3, external_id=str(file.resolve()),
                )
                imported += created
                updated += not created
                projects.add(project)
        await self._activity.record("claude_memories_imported", f"{imported} new, {updated} updated",
                                    imported=imported, updated=updated)
        return {"imported": imported, "updated": updated, "projects": sorted(projects)}


# ---------------------------------------------------------------------------

def _words(text: str) -> set[str]:
    return {w for w in tokenize(text) if w not in _STOP}


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Minimal YAML frontmatter reader (flat keys + one nested level flattened)."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    meta: dict[str, str] = {}
    for line in text[3:end].splitlines():
        match = re.match(r"^\s*([A-Za-z_][\w-]*)\s*:\s*(.*)$", line)
        if match and match.group(2):
            meta[match.group(1)] = match.group(2).strip().strip('"').strip("'")
    return meta, text[end + 4:].lstrip("\n")


def decode_claude_project(folder: str) -> str:
    """Claude Code stores projects as the path with every non-alphanumeric char -> '-'
    ('c--Users-me-Desktop-My-App'). Walk the real filesystem to recover the folder
    name; fall back to the last dash-separated segment."""
    match = re.match(r"^([A-Za-z])--(.*)$", folder)
    current = Path(f"{match.group(1)}:/") if match else Path("/")
    rest = match.group(2) if match else folder.lstrip("-")
    try:
        while rest:
            best = None
            for child in current.iterdir():
                if not child.is_dir():
                    continue
                encoded = re.sub(r"[^A-Za-z0-9]", "-", child.name).lower()
                if rest.lower() == encoded or rest.lower().startswith(encoded + "-"):
                    if best is None or len(encoded) > len(best[1]):
                        best = (child, encoded)
            if best is None:
                break
            current, rest = best[0], rest[len(best[1]) + 1:]
        if not rest:
            return current.name
    except OSError:
        pass
    return folder.split("-")[-1]
