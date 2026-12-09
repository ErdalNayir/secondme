"""SQLAlchemy implementations of the repository contracts.

`ScopedRepository` is the multi-tenant base: every query is filtered by the
current request scope's workspace and every insert is stamped with it. Without a
scope it raises (fail closed). Identity tables (users, workspaces, memberships,
tokens) use the unscoped `SqlRepository`.
"""

import math
from dataclasses import fields
from typing import Any

from sqlalchemy import delete, func, select, update

from secondme.application.common.scope import current_scope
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
from secondme.domain.entities.work import JOB_FAILED, JOB_QUEUED, JOB_RUNNING
from secondme.domain.repositories import (
    ActivityRepository,
    AgentRepository,
    AuditRepository,
    ConnectionRepository,
    CustomToolRepository,
    EmbeddingRepository,
    EvalCaseRepository,
    EvalRunRepository,
    JobRepository,
    MembershipRepository,
    MemoryRepository,
    NotificationRepository,
    ProviderRepository,
    ResourceRepository,
    RunnerRepository,
    SkillCandidateRepository,
    SkillRepository,
    TeamRepository,
    TokenRepository,
    UserRepository,
    WatchRepository,
    WorkspaceRepository,
)
from secondme.infrastructure.database.models import (
    ActivityModel,
    AgentModel,
    ApiTokenModel,
    AuditEventModel,
    ConnectionModel,
    CustomToolModel,
    EmbeddingModel,
    EvalCaseModel,
    EvalRunModel,
    JobModel,
    MembershipModel,
    MemoryModel,
    NotificationModel,
    ProviderModel,
    ResourceModel,
    RunnerModel,
    SkillCandidateModel,
    SkillModel,
    TeamModel,
    UserModel,
    WatchModel,
    WorkspaceModel,
)


class SqlRepository:
    """Unscoped CRUD with dataclass <-> row mapping by field name."""

    model: Any = None
    entity: Any = None
    order_by: str = "created_at"

    def __init__(self, session_factory):
        self._session_factory = session_factory
        self._fields = [f.name for f in fields(self.entity)]

    # -- mapping ------------------------------------------------------------

    def _to_domain(self, row) -> Any:
        values = {}
        for name in self._fields:
            value = getattr(row, name)
            values[name] = list(value) if isinstance(value, list) else (dict(value) if isinstance(value, dict) else value)
        return self.entity(**values)

    def _to_row(self, entity) -> Any:
        return self.model(**{name: getattr(entity, name) for name in self._fields})

    # -- scoping hooks (no-ops here) ------------------------------------------

    def _filter(self, query):
        return query

    def _stamp(self, entity) -> None:
        return None

    def _get_row(self, session, entity_id: str):
        return session.scalars(self._filter(select(self.model).where(self.model.id == entity_id))).first()

    # -- CRUD ---------------------------------------------------------------

    async def add(self, entity):
        self._stamp(entity)
        with self._session_factory() as session:
            session.add(self._to_row(entity))
            session.commit()
        return entity

    async def get_by_id(self, entity_id: str):
        with self._session_factory() as session:
            row = self._get_row(session, entity_id)
            return self._to_domain(row) if row else None

    async def list_all(self):
        with self._session_factory() as session:
            query = self._filter(select(self.model)).order_by(getattr(self.model, self.order_by).desc())
            return [self._to_domain(row) for row in session.scalars(query).all()]

    async def update(self, entity):
        with self._session_factory() as session:
            row = self._get_row(session, entity.id)
            if row is None:
                raise ValueError(f"{self.entity.__name__} {entity.id} does not exist")
            for name in self._fields:
                if name not in ("id", "workspace_id", "created_by"):
                    setattr(row, name, getattr(entity, name))
            session.commit()
        return entity

    async def delete(self, entity_id: str) -> bool:
        with self._session_factory() as session:
            row = self._get_row(session, entity_id)
            if row is None:
                return False
            session.delete(row)
            session.commit()
            return True

    async def _first_where(self, *criteria):
        with self._session_factory() as session:
            row = session.scalars(self._filter(select(self.model).where(*criteria)).limit(1)).first()
            return self._to_domain(row) if row else None

    async def _all_where(self, *criteria):
        with self._session_factory() as session:
            query = self._filter(select(self.model).where(*criteria)).order_by(getattr(self.model, self.order_by).desc())
            return [self._to_domain(row) for row in session.scalars(query).all()]


class ScopedRepository(SqlRepository):
    """Workspace-isolated repository: reads and writes only the current workspace."""

    def _filter(self, query):
        return query.where(self.model.workspace_id == current_scope().workspace_id)

    def _stamp(self, entity) -> None:
        scope = current_scope()
        entity.workspace_id = scope.workspace_id
        entity.created_by = entity.created_by or scope.user_id


# ---------------------------------------------------------------- workspace data

class SqlResourceRepository(ScopedRepository, ResourceRepository):
    model, entity = ResourceModel, Resource

    async def get_by_url(self, url: str) -> Resource | None:
        return await self._first_where(ResourceModel.url == url)


class SqlSkillRepository(ScopedRepository, SkillRepository):
    model, entity = SkillModel, Skill

    async def get_by_name(self, name: str) -> Skill | None:
        return await self._first_where(func.lower(SkillModel.name) == name.strip().lower())


class SqlAgentRepository(ScopedRepository, AgentRepository):
    model, entity = AgentModel, AgentProfile

    async def get_by_name(self, name: str) -> AgentProfile | None:
        return await self._first_where(func.lower(AgentModel.name) == name.strip().lower())


class SqlTeamRepository(ScopedRepository, TeamRepository):
    model, entity = TeamModel, Team

    async def get_by_name(self, name: str) -> Team | None:
        return await self._first_where(func.lower(TeamModel.name) == name.strip().lower())


class SqlActivityRepository(ScopedRepository, ActivityRepository):
    model, entity = ActivityModel, ActivityEvent

    async def list_recent(self, limit: int = 50, kind: str | None = None) -> list[ActivityEvent]:
        with self._session_factory() as session:
            query = self._filter(select(ActivityModel)).order_by(ActivityModel.created_at.desc()).limit(limit)
            if kind:
                query = query.where(ActivityModel.kind == kind)
            return [self._to_domain(row) for row in session.scalars(query).all()]


class SqlMemoryRepository(ScopedRepository, MemoryRepository):
    model, entity = MemoryModel, Memory
    order_by = "updated_at"

    async def list_for(self, project: str | None = None, kind: str | None = None) -> list[Memory]:
        criteria = []
        if project is not None:
            criteria.append(MemoryModel.project == project)
        if kind:
            criteria.append(MemoryModel.kind == kind)
        return await self._all_where(*criteria)

    async def get_by_external_id(self, external_id: str) -> Memory | None:
        return await self._first_where(MemoryModel.external_id == external_id)


class SqlProviderRepository(ScopedRepository, ProviderRepository):
    model, entity = ProviderModel, Provider


# ---------------------------------------------------------------- identity

class SqlUserRepository(SqlRepository, UserRepository):
    model, entity = UserModel, User

    async def get_by_email(self, email: str) -> User | None:
        return await self._first_where(func.lower(UserModel.email) == email.strip().lower())

    async def count(self) -> int:
        with self._session_factory() as session:
            return session.scalar(select(func.count()).select_from(UserModel)) or 0


class SqlWorkspaceRepository(SqlRepository, WorkspaceRepository):
    model, entity = WorkspaceModel, Workspace

    async def list_by_ids(self, ids: list[str]) -> list[Workspace]:
        return await self._all_where(WorkspaceModel.id.in_(ids)) if ids else []


class SqlMembershipRepository(SqlRepository, MembershipRepository):
    model, entity = MembershipModel, Membership

    async def get(self, workspace_id: str, user_id: str) -> Membership | None:
        return await self._first_where(MembershipModel.workspace_id == workspace_id, MembershipModel.user_id == user_id)

    async def for_user(self, user_id: str) -> list[Membership]:
        return await self._all_where(MembershipModel.user_id == user_id)

    async def for_workspace(self, workspace_id: str) -> list[Membership]:
        return await self._all_where(MembershipModel.workspace_id == workspace_id)


class SqlTokenRepository(SqlRepository, TokenRepository):
    model, entity = ApiTokenModel, ApiToken

    async def get_by_hash(self, token_hash: str) -> ApiToken | None:
        return await self._first_where(ApiTokenModel.token_hash == token_hash)

    async def for_user(self, user_id: str) -> list[ApiToken]:
        return await self._all_where(ApiTokenModel.user_id == user_id)



# ---------------------------------------------------------------- background work

class SqlJobRepository(ScopedRepository, JobRepository):
    model, entity = JobModel, Job

    async def get_unscoped(self, job_id: str) -> Job | None:
        with self._session_factory() as session:
            row = session.get(JobModel, job_id)
            return self._to_domain(row) if row else None

    async def save_unscoped(self, job: Job) -> Job:
        with self._session_factory() as session:
            row = session.get(JobModel, job.id)
            for name in self._fields:
                if name not in ("id", "workspace_id", "created_by"):
                    setattr(row, name, getattr(job, name))
            session.commit()
        return job

    async def next_for_runner(self, runner_id: str) -> Job | None:
        """Atomically claim the oldest queued task of a runner."""
        with self._session_factory() as session:
            row = session.scalars(select(JobModel).where(JobModel.runner_id == runner_id, JobModel.status == JOB_QUEUED)
                                  .order_by(JobModel.created_at).limit(1)).first()
            if row is None:
                return None
            claimed = session.execute(update(JobModel).where(JobModel.id == row.id, JobModel.status == JOB_QUEUED)
                                      .values(status=JOB_RUNNING)).rowcount
            session.commit()
            if not claimed:
                return None
            session.expire_all()
            return self._to_domain(session.get(JobModel, row.id))

    def status_now(self, job_id: str) -> str:
        with self._session_factory() as session:
            row = session.get(JobModel, job_id)
            return row.status if row else "cancelled"

    def save_events_now(self, job_id: str, events: list) -> None:
        with self._session_factory() as session:
            row = session.get(JobModel, job_id)
            if row is not None:
                row.events = list(events)
                session.commit()

    async def fail_interrupted(self) -> int:
        """Server jobs left 'running' by a restart can't resume: mark them failed."""
        with self._session_factory() as session:
            count = session.execute(update(JobModel).where(JobModel.status == JOB_RUNNING, JobModel.runner_id == "")
                                    .values(status=JOB_FAILED, error="Interrupted by a server restart")).rowcount
            session.commit()
            return count


class SqlRunnerRepository(SqlRepository, RunnerRepository):
    model, entity = RunnerModel, Runner

    async def for_user(self, user_id: str) -> list[Runner]:
        return await self._all_where(RunnerModel.user_id == user_id)


# ---------------------------------------------------------------- semantic index, discovery, evals

class SqlEmbeddingRepository(ScopedRepository, EmbeddingRepository):
    model, entity = EmbeddingModel, Embedding

    async def get_for(self, owner_type: str, owner_id: str, model: str) -> Embedding | None:
        return await self._first_where(EmbeddingModel.owner_type == owner_type, EmbeddingModel.owner_id == owner_id,
                                       EmbeddingModel.model == model)

    async def delete_for(self, owner_type: str, owner_id: str) -> None:
        with self._session_factory() as session:
            session.execute(self._filter(delete(EmbeddingModel)).where(EmbeddingModel.owner_type == owner_type,
                                                                       EmbeddingModel.owner_id == owner_id))
            session.commit()

    async def nearest(self, owner_type: str, model: str, vector: list[float], limit: int) -> list[tuple[str, float]]:
        with self._session_factory() as session:
            criteria = (EmbeddingModel.owner_type == owner_type, EmbeddingModel.model == model)
            if session.bind.dialect.name == "postgresql":
                # pgvector computes the cosine distance inside the database (<=> operator)
                from pgvector.sqlalchemy import Vector
                from sqlalchemy import Float, literal

                query_vector = literal([float(x) for x in vector], type_=Vector())
                distance = EmbeddingModel.vector.op("<=>", return_type=Float)(query_vector)
                query = self._filter(select(EmbeddingModel.owner_id, distance.label("d"))).where(*criteria)
                rows = session.execute(query.order_by(distance).limit(limit)).all()
                return [(row.owner_id, 1.0 - float(row.d)) for row in rows]
            rows = session.execute(self._filter(select(EmbeddingModel.owner_id, EmbeddingModel.vector)).where(*criteria)).all()
        scored = [(row.owner_id, _cosine(vector, row.vector)) for row in rows]
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:limit]


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


class SqlSkillCandidateRepository(ScopedRepository, SkillCandidateRepository):
    model, entity = SkillCandidateModel, SkillCandidate

    async def get_by_source(self, source_url: str) -> SkillCandidate | None:
        return await self._first_where(SkillCandidateModel.source_url == source_url)


class SqlEvalCaseRepository(ScopedRepository, EvalCaseRepository):
    model, entity = EvalCaseModel, EvalCase

    async def for_skill(self, skill_id: str) -> list[EvalCase]:
        return list(reversed(await self._all_where(EvalCaseModel.skill_id == skill_id)))


class SqlEvalRunRepository(ScopedRepository, EvalRunRepository):
    model, entity = EvalRunModel, EvalRun

    async def for_skill(self, skill_id: str) -> list[EvalRun]:
        return await self._all_where(EvalRunModel.skill_id == skill_id)



class SqlConnectionRepository(ScopedRepository, ConnectionRepository):
    model, entity = ConnectionModel, Connection

    async def get_by_state_hash(self, state_hash: str) -> Connection | None:
        if not state_hash:
            return None
        with self._session_factory() as session:
            row = session.scalars(select(ConnectionModel).where(ConnectionModel.oauth_state_hash == state_hash)).first()
            return self._to_domain(row) if row else None

    async def save_unscoped(self, connection: Connection) -> Connection:
        with self._session_factory() as session:
            row = session.get(ConnectionModel, connection.id)
            for name in self._fields:
                if name not in ("id", "workspace_id", "created_by"):
                    setattr(row, name, getattr(connection, name))
            session.commit()
        return connection



class SqlAuditRepository(SqlRepository, AuditRepository):
    model, entity = AuditEventModel, AuditEvent

    async def page(self, workspace_id: str, page: int, page_size: int, action: str = "",
                   outcome: str = "", actor: str = "") -> tuple[list[AuditEvent], int]:
        criteria = [AuditEventModel.workspace_id == workspace_id]
        if actor:
            criteria.append(AuditEventModel.actor_email.like(f"%{actor}%"))
        if action:
            criteria.append(AuditEventModel.action.like(f"{action}%"))
        if outcome:
            criteria.append(AuditEventModel.outcome == outcome)
        with self._session_factory() as session:
            total = session.scalar(select(func.count()).select_from(AuditEventModel).where(*criteria)) or 0
            rows = session.scalars(select(AuditEventModel).where(*criteria).order_by(AuditEventModel.created_at.desc())
                                   .offset((max(page, 1) - 1) * page_size).limit(page_size)).all()
            return [self._to_domain(row) for row in rows], total


    async def purge(self, default_days: int, system_days: int) -> int:
        from datetime import timedelta

        from corewishlib.utils import utc_now_naive

        now, removed = utc_now_naive(), 0
        with self._session_factory() as session:
            for workspace_id in session.scalars(select(AuditEventModel.workspace_id).distinct()).all():
                if workspace_id:
                    workspace = session.get(WorkspaceModel, workspace_id)
                    days = int(((workspace.settings or {}) if workspace else {}).get("audit_retention_days") or default_days)
                else:
                    days = system_days
                removed += session.execute(delete(AuditEventModel).where(
                    AuditEventModel.workspace_id == workspace_id,
                    AuditEventModel.created_at < now - timedelta(days=max(1, days)))).rowcount or 0
            session.commit()
        return removed


class SqlNotificationRepository(SqlRepository, NotificationRepository):
    model, entity = NotificationModel, Notification

    async def for_user(self, user_id: str, limit: int = 30, unread_only: bool = False) -> list[Notification]:
        query = select(NotificationModel).where(NotificationModel.user_id == user_id)
        if unread_only:
            query = query.where(NotificationModel.read_at.is_(None))
        with self._session_factory() as session:
            rows = session.scalars(query.order_by(NotificationModel.created_at.desc()).limit(limit)).all()
            return [self._to_domain(row) for row in rows]

    async def unread_count(self, user_id: str) -> int:
        with self._session_factory() as session:
            return session.scalar(select(func.count()).select_from(NotificationModel).where(
                NotificationModel.user_id == user_id, NotificationModel.read_at.is_(None))) or 0

    async def mark_read(self, user_id: str, notification_id: str | None = None) -> int:
        from corewishlib.utils import utc_now_naive

        criteria = [NotificationModel.user_id == user_id, NotificationModel.read_at.is_(None)]
        if notification_id:
            criteria.append(NotificationModel.id == notification_id)
        with self._session_factory() as session:
            changed = session.execute(update(NotificationModel).where(*criteria).values(read_at=utc_now_naive())).rowcount
            session.commit()
            return changed or 0

    async def exists_since(self, user_id: str, title: str, since) -> bool:
        with self._session_factory() as session:
            return session.scalar(select(func.count()).select_from(NotificationModel).where(
                NotificationModel.user_id == user_id, NotificationModel.title == title,
                NotificationModel.created_at >= since)) > 0



class SqlWatchRepository(ScopedRepository, WatchRepository):
    model, entity = WatchModel, Watch

    async def all_active(self) -> list[Watch]:
        with self._session_factory() as session:
            rows = session.scalars(select(WatchModel).where(WatchModel.active.is_(True))).all()
            return [self._to_domain(row) for row in rows]

    async def save_unscoped(self, watch: Watch) -> Watch:
        with self._session_factory() as session:
            session.merge(self._to_row(watch))
            session.commit()
        return watch


class SqlCustomToolRepository(ScopedRepository, CustomToolRepository):
    model, entity = CustomToolModel, CustomTool

    async def get_by_name(self, name: str) -> CustomTool | None:
        return await self._first_where(CustomToolModel.name == name)
