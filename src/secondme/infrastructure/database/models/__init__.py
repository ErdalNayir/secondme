"""ORM models. Importing this package registers every table on Base.metadata."""

from secondme.infrastructure.database.models.tables import (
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

__all__ = [
    "ActivityModel", "AgentModel", "ApiTokenModel", "MembershipModel", "MemoryModel", "ProviderModel",
    "ResourceModel", "SkillModel", "TeamModel", "UserModel", "WorkspaceModel", "JobModel", "RunnerModel",
    "EmbeddingModel", "SkillCandidateModel", "EvalCaseModel", "EvalRunModel", "ConnectionModel",
    "AuditEventModel", "NotificationModel", "WatchModel", "CustomToolModel",
]
