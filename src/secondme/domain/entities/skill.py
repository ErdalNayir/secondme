"""Skill — a reusable, named procedure the brain (or an agent) can run."""

from dataclasses import dataclass, field
from datetime import datetime

from corewishlib.utils import utc_now_naive


@dataclass(slots=True)
class Skill:
    id: str
    name: str
    description: str
    # How to do the job. `{{input}}` is replaced with the run input.
    instructions: str
    # Keywords that make the brain pick this skill automatically in chat.
    triggers: list[str] = field(default_factory=list)
    # Brain tools the skill may use (see GET /tools).
    tools: list[str] = field(default_factory=list)
    # Model provider id (Settings); "" = the default provider.
    provider_id: str = ""
    source: str = ""  # "" (SecondMe) | claude-code (imported from ~/.claude/skills)
    run_count: int = 0
    created_at: datetime = field(default_factory=utc_now_naive)
    # Tenancy: set automatically by the repository from the request scope.
    workspace_id: str = ""
    created_by: str = ""
