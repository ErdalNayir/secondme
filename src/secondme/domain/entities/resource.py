"""Resource — one thing your brain remembers: a URL (tool, library, article) or a note."""

from dataclasses import dataclass, field
from datetime import datetime

from corewishlib.utils import utc_now_naive

KIND_URL = "url"
KIND_NOTE = "note"


@dataclass(slots=True)
class Resource:
    id: str
    kind: str  # url | note
    title: str
    url: str = ""
    summary: str = ""
    # Extracted page text / note body (used for search and as agent context).
    content: str = ""
    tags: list[str] = field(default_factory=list)
    category: str = ""  # e.g. library, ai-tool, article, video, repo
    source: str = "manual"  # manual | chat | bookmarks-import | builder
    open_count: int = 0
    created_at: datetime = field(default_factory=utc_now_naive)
    last_opened_at: datetime | None = None
    # Tenancy: set automatically by the repository from the request scope.
    workspace_id: str = ""
    created_by: str = ""
