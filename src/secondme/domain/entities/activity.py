"""ActivityEvent — the brain's history: what you saved, asked, ran and opened.

This log is what the habit view and the agents learn your patterns from.
"""

from dataclasses import dataclass, field
from datetime import datetime

from corewishlib.utils import utc_now_naive


@dataclass(slots=True)
class ActivityEvent:
    id: str
    kind: str  # resource_saved | resource_opened | chat | skill_run | team_run | built | ...
    subject: str
    detail: dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=utc_now_naive)
    # Tenancy: set automatically by the repository from the request scope.
    workspace_id: str = ""
    created_by: str = ""
