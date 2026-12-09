"""Integration use cases: connect Claude Code / VS Code, hooks, skills import/export."""

from dataclasses import dataclass
from typing import ClassVar
from uuid import uuid4

from corewishlib.cqrs import Command, Query
from corewishlib.exceptions import BusinessException, NotFoundException

from secondme.application.activity.log import ActivityLog
from secondme.application.common.scope import current_scope
from secondme.application.identity.service import IdentityService
from secondme.domain.entities import Skill
from secondme.domain.repositories import ActivityRepository, SkillRepository
from secondme.infrastructure.services.integrations import IntegrationService


def _guard(fn):
    """Config/CLI problems are user-fixable: report them as 400s with the reason."""
    try:
        return fn()
    except (RuntimeError, FileExistsError, OSError) as exc:
        raise BusinessException(str(exc)) from exc


@dataclass(slots=True)
class IntegrationStatusQuery(Query):
    pass


class IntegrationStatusHandler:
    def __init__(self, integrations: IntegrationService, activity: ActivityRepository):
        self._integrations = integrations
        self._activity = activity

    async def handle(self, query: IntegrationStatusQuery) -> dict:
        status = self._integrations.status()
        recent = [e for e in await self._activity.list_recent(limit=300) if e.detail.get("source") in ("mcp", "hook")]
        status["recent_calls"] = [{"kind": e.kind, "subject": e.subject, "at": e.created_at.isoformat() + "Z",
                                   "project": e.detail.get("project", "")} for e in recent[:15]]
        return status


@dataclass(slots=True)
class ConnectCommand(Command):
    local_only: ClassVar[bool] = True
    target: str  # claude-code | vscode | hooks
    enabled: bool = True


class ConnectHandler:
    def __init__(self, integrations: IntegrationService, activity: ActivityLog, identity: IdentityService):
        self._integrations = integrations
        self._activity = activity
        self._identity = identity

    async def _ensure_client_config(self) -> None:
        """The MCP server and hooks authenticate with a personal token from client.json."""
        from secondme.client import ClientConfig
        from secondme.infrastructure.config.settings import settings

        local = f"http://127.0.0.1:{settings.PORT}"
        config = ClientConfig.load()
        if config.ready and config.server == local:
            return
        user = await self._identity.get_user(current_scope().user_id)
        _, plaintext = await self._identity.create_token(user, "claude-code / vscode (this computer)")
        ClientConfig(server=local, token=plaintext, workspace=config.workspace).save()

    async def handle(self, command: ConnectCommand) -> dict:
        svc = self._integrations
        if command.enabled:
            await self._ensure_client_config()
        if command.target == "claude-code":
            message = _guard(svc.connect_claude_code if command.enabled else svc.disconnect_claude_code)
        elif command.target == "vscode":
            message = str(_guard(lambda: svc.connect_vscode(command.enabled)))
        elif command.target == "hooks":
            message = str(_guard(lambda: svc.set_hooks(command.enabled)))
        else:
            raise BusinessException("target must be claude-code, vscode or hooks")
        await self._activity.record("integration", f"{command.target} {'on' if command.enabled else 'off'}")
        return {"message": message, "status": svc.status()}


@dataclass(slots=True)
class ImportClaudeSkillsCommand(Command):
    local_only: ClassVar[bool] = True
    pass


class ImportClaudeSkillsHandler:
    def __init__(self, integrations: IntegrationService, skills: SkillRepository):
        self._integrations = integrations
        self._skills = skills

    async def handle(self, command: ImportClaudeSkillsCommand) -> dict:
        imported = updated = skipped = 0
        for spec in self._integrations.read_claude_skills():
            existing = await self._skills.get_by_name(spec["name"])
            if existing and existing.source != "claude-code":
                skipped += 1  # a SecondMe skill with the same name: leave it alone
                continue
            if existing:
                existing.description, existing.instructions = spec["description"], spec["instructions"]
                await self._skills.update(existing)
                updated += 1
            else:
                await self._skills.add(Skill(
                    id=str(uuid4()), name=spec["name"], description=spec["description"],
                    instructions=spec["instructions"], source="claude-code",
                ))
                imported += 1
        return {"imported": imported, "updated": updated, "skipped": skipped}


@dataclass(slots=True)
class ExportSkillCommand(Command):
    local_only: ClassVar[bool] = True
    skill_id: str


class ExportSkillHandler:
    def __init__(self, integrations: IntegrationService, skills: SkillRepository):
        self._integrations = integrations
        self._skills = skills

    async def handle(self, command: ExportSkillCommand) -> dict:
        skill = await self._skills.get_by_id(command.skill_id)
        if skill is None:
            raise NotFoundException("Skill not found")
        if skill.source == "claude-code":
            raise BusinessException("This skill came from Claude Code — it is already there")
        path = _guard(lambda: self._integrations.write_claude_skill(skill.name, skill.description, skill.instructions))
        return {"path": path}
