"""AgentProfile — the definition of an agent: role, prompt, skills, tools, model and worker type."""

from dataclasses import dataclass, field
from datetime import datetime

from corewishlib.utils import utc_now_naive

WORKER_TYPES = ("", "coder", "claude-code", "cli")


@dataclass(slots=True)
class AgentProfile:
    id: str
    name: str
    role: str
    system_prompt: str = ""
    skill_ids: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    # Model provider id (Settings); "" = the default provider.
    provider_id: str = ""
    # "" = thinker (plans/reviews in text). Workers change a project folder:
    # "coder" (built-in, any provider), "claude-code" (Claude Code CLI), "cli" (command template).
    worker: str = ""
    # allow_commands: bool, timeout: int (s), max_steps: int, command: str (cli template)
    worker_config: dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=utc_now_naive)
    # Tenancy: set automatically by the repository from the request scope.
    workspace_id: str = ""
    created_by: str = ""
