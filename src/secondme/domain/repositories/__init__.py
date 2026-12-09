"""Repository contracts implemented by infrastructure.

One generic CRUD contract plus a distinct subclass per entity, so the
mediator can inject each repository by type.
"""

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from secondme.domain.entities import (
    ActivityEvent,
    AgentProfile,
    ApiToken,
    AuditEvent,
    Connection,
    CustomTool,
    Embedding,
    EvalCase,
    EvalRun,
    Job,
    Membership,
    Memory,
    Notification,
    Provider,
    Resource,
    Runner,
    Skill,
    SkillCandidate,
    Team,
    User,
    Watch,
    Workspace,
)

T = TypeVar("T")


class Repository(ABC, Generic[T]):
    @abstractmethod
    async def add(self, entity: T) -> T:
        """Persist a new entity and return it."""

    @abstractmethod
    async def get_by_id(self, entity_id: str) -> T | None:
        """Return the entity, or None when it does not exist."""

    @abstractmethod
    async def list_all(self) -> list[T]:
        """Return all entities, newest first."""

    @abstractmethod
    async def update(self, entity: T) -> T:
        """Persist changes to an existing entity."""

    @abstractmethod
    async def delete(self, entity_id: str) -> bool:
        """Remove the entity. Returns False when it did not exist."""


class ResourceRepository(Repository[Resource]):
    @abstractmethod
    async def get_by_url(self, url: str) -> Resource | None:
        """Return the resource saved for this exact URL, if any."""


class SkillRepository(Repository[Skill]):
    @abstractmethod
    async def get_by_name(self, name: str) -> Skill | None:
        """Case-insensitive lookup by skill name."""


class AgentRepository(Repository[AgentProfile]):
    @abstractmethod
    async def get_by_name(self, name: str) -> AgentProfile | None:
        """Case-insensitive lookup by agent name."""


class TeamRepository(Repository[Team]):
    @abstractmethod
    async def get_by_name(self, name: str) -> Team | None:
        """Case-insensitive lookup by team name."""


class ActivityRepository(Repository[ActivityEvent]):
    @abstractmethod
    async def list_recent(self, limit: int = 50, kind: str | None = None) -> list[ActivityEvent]:
        """Newest events first, optionally filtered by kind."""


class MemoryRepository(Repository[Memory]):
    @abstractmethod
    async def list_for(self, project: str | None = None, kind: str | None = None) -> list[Memory]:
        """Memories of one project (None = all projects), newest first."""

    @abstractmethod
    async def get_by_external_id(self, external_id: str) -> Memory | None:
        """The memory imported from this origin, if any."""


class ProviderRepository(Repository[Provider]):
    """Model providers of the current workspace."""


# ---- identity (not workspace-scoped) ----

class UserRepository(Repository[User]):
    @abstractmethod
    async def get_by_email(self, email: str) -> User | None: ...

    @abstractmethod
    async def count(self) -> int: ...


class WorkspaceRepository(Repository[Workspace]):
    @abstractmethod
    async def list_by_ids(self, ids: list[str]) -> list[Workspace]: ...


class MembershipRepository(Repository[Membership]):
    @abstractmethod
    async def get(self, workspace_id: str, user_id: str) -> Membership | None: ...

    @abstractmethod
    async def for_user(self, user_id: str) -> list[Membership]: ...

    @abstractmethod
    async def for_workspace(self, workspace_id: str) -> list[Membership]: ...


class TokenRepository(Repository[ApiToken]):
    @abstractmethod
    async def get_by_hash(self, token_hash: str) -> ApiToken | None: ...

    @abstractmethod
    async def for_user(self, user_id: str) -> list[ApiToken]: ...



# ---- background work, semantic index, discovery, evals ----

class JobRepository(Repository[Job]):
    """Workspace-scoped CRUD, plus unscoped access for the executor and the runner protocol."""

    @abstractmethod
    async def get_unscoped(self, job_id: str) -> Job | None: ...

    @abstractmethod
    async def save_unscoped(self, job: Job) -> Job: ...

    @abstractmethod
    async def next_for_runner(self, runner_id: str) -> Job | None: ...

    @abstractmethod
    async def fail_interrupted(self) -> int: ...

    # synchronous (progress events are emitted from sync code paths)
    @abstractmethod
    def status_now(self, job_id: str) -> str: ...

    @abstractmethod
    def save_events_now(self, job_id: str, events: list) -> None: ...


class RunnerRepository(Repository[Runner]):
    @abstractmethod
    async def for_user(self, user_id: str) -> list[Runner]: ...


class EmbeddingRepository(Repository[Embedding]):
    @abstractmethod
    async def get_for(self, owner_type: str, owner_id: str, model: str) -> Embedding | None: ...

    @abstractmethod
    async def nearest(self, owner_type: str, model: str, vector: list[float], limit: int) -> list[tuple[str, float]]:
        """(owner_id, cosine similarity) best first."""

    @abstractmethod
    async def delete_for(self, owner_type: str, owner_id: str) -> None: ...


class SkillCandidateRepository(Repository[SkillCandidate]):
    @abstractmethod
    async def get_by_source(self, source_url: str) -> SkillCandidate | None: ...


class EvalCaseRepository(Repository[EvalCase]):
    @abstractmethod
    async def for_skill(self, skill_id: str) -> list[EvalCase]: ...


class EvalRunRepository(Repository[EvalRun]):
    @abstractmethod
    async def for_skill(self, skill_id: str) -> list[EvalRun]: ...



class ConnectionRepository(Repository[Connection]):
    @abstractmethod
    async def get_by_state_hash(self, state_hash: str) -> Connection | None:
        """Unscoped: the OAuth callback arrives without a session (cross-site redirect)."""

    @abstractmethod
    async def save_unscoped(self, connection: Connection) -> Connection: ...


__all__ = [
    "Repository", "ResourceRepository", "SkillRepository", "AgentRepository",
    "TeamRepository", "ActivityRepository", "MemoryRepository", "ProviderRepository",
    "UserRepository", "WorkspaceRepository", "MembershipRepository", "TokenRepository", "JobRepository",
    "RunnerRepository", "EmbeddingRepository", "SkillCandidateRepository", "EvalCaseRepository", "EvalRunRepository",
    "ConnectionRepository",
]


class AuditRepository(ABC):
    """Append-only audit log (not workspace-scoped: callers pass the workspace explicitly)."""

    @abstractmethod
    async def add(self, event: AuditEvent) -> AuditEvent:
        """Append one event."""

    @abstractmethod
    async def page(self, workspace_id: str, page: int, page_size: int, action: str = "",
                   outcome: str = "", actor: str = "") -> tuple[list[AuditEvent], int]:
        """Newest first; returns (events of the page, total)."""

    @abstractmethod
    async def purge(self, default_days: int, system_days: int) -> int:
        """Delete events older than each workspace's retention (system log: system_days)."""


class NotificationRepository(ABC):
    """Per-person notifications (across all of that person's workspaces)."""

    @abstractmethod
    async def add(self, notification: Notification) -> Notification:
        """Store one notification."""

    @abstractmethod
    async def for_user(self, user_id: str, limit: int = 30, unread_only: bool = False) -> list[Notification]:
        """Newest first."""

    @abstractmethod
    async def unread_count(self, user_id: str) -> int:
        """How many the person hasn't read."""

    @abstractmethod
    async def mark_read(self, user_id: str, notification_id: str | None = None) -> int:
        """Mark one (or all, when id is None) as read; returns how many changed."""

    @abstractmethod
    async def exists_since(self, user_id: str, title: str, since) -> bool:
        """True when the same title was sent to this person after `since` (de-duplication)."""


class WatchRepository(Repository[Watch]):
    @abstractmethod
    async def all_active(self) -> list[Watch]:
        """Every active watch of every workspace (the background checker)."""

    @abstractmethod
    async def save_unscoped(self, watch: Watch) -> Watch:
        """Persist a watch outside a request scope."""


class CustomToolRepository(Repository[CustomTool]):
    @abstractmethod
    async def get_by_name(self, name: str) -> CustomTool | None:
        """The tool with this name in the current workspace."""
