"""Memory — something worth remembering across sessions: a fact, decision, preference...

Memories belong to a project (usually a code repo folder name) or are global
(project == "") and then apply everywhere, e.g. "answer short", "I use Python 3.12".
They are written by you (UI), by Claude Code / VS Code (MCP) and imported from
Claude Code's own memory files.
"""

from dataclasses import dataclass, field
from datetime import datetime

from corewishlib.utils import utc_now_naive

MEMORY_KINDS = ("fact", "decision", "preference", "feedback", "todo", "reference", "user", "project", "session")


@dataclass(slots=True)
class Memory:
    id: str
    content: str
    project: str = ""  # "" = global
    kind: str = "fact"
    title: str = ""
    tags: list[str] = field(default_factory=list)
    source: str = "ui"  # ui | mcp | claude-code-import | hook | chat
    importance: int = 3  # 1 (trivia) .. 5 (critical, always loaded)
    use_count: int = 0
    # Stable id of the origin (e.g. an imported file path) so re-imports update instead of duplicating.
    external_id: str = ""
    created_at: datetime = field(default_factory=utc_now_naive)
    updated_at: datetime = field(default_factory=utc_now_naive)
    last_used_at: datetime | None = None
    # Tenancy: set automatically by the repository from the request scope.
    workspace_id: str = ""
    created_by: str = ""
