"""AuditBehavior — every Command through the mediator is audited automatically.

Everything a person does through SecondMe is recorded: chats, saves, runs, settings, deletions...
(agent tool calls and web searches are recorded by the brain runtime). Only the Claude Code prompt
log hook is skipped. A denied command is recorded too ("denied"), and so is one that failed.
Important changes made by someone else alert the workspace owners. Old events are purged after
the workspace's retention (default 3 days).
"""

import re
from collections.abc import Awaitable, Callable
from dataclasses import asdict, is_dataclass
from typing import Any

from corewishlib.cqrs import Command, PipelineBehavior
from corewishlib.exceptions import AuthorizationException, CommonException

from secondme.application.audit.service import AuditLog
from secondme.application.common.scope import try_scope

ROUTINE = {"RecordActivityCommand"}  # Claude Code prompt hook: already the activity feed
# Changes other owners should hear about (pop-up + bell)
ALERT_OWNERS = {
    "save_provider": "A model provider was added or changed",
    "delete_provider": "A model provider was removed",
    "update_settings": "AI settings were changed",
    "connect": "Claude Code / VS Code integration was changed",
    "approve_candidate": "A skill from the web was installed",
    "delete_skill": "A skill was deleted",
    "delete_agent": "An agent was deleted",
    "delete_team": "A team was deleted",
}
_TARGET_KEYS = ("name", "title", "provider_id", "skill_id", "agent_id", "team_id", "target_id", "memory_id",
                "resource_id", "candidate_id", "case_id", "job_id", "url", "target", "kind", "message", "query",
                "description", "content")


def action_name(message: Any) -> str:
    name = type(message).__name__.removesuffix("Command")
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def _fields(message: Any) -> dict:
    return asdict(message) if is_dataclass(message) else {}


def _target(fields: dict) -> str:
    for source in (fields, fields.get("provider") or {}, fields.get("changes") or {}):
        if isinstance(source, dict):
            for key in _TARGET_KEYS:
                if source.get(key):
                    return str(source[key])
    return ""


class AuditBehavior(PipelineBehavior):
    def __init__(self, audit: AuditLog, notifier=None):
        self._audit = audit
        self._notifier = notifier

    async def handle(self, message: Any, next_handler: Callable[[], Awaitable[Any]]) -> Any:
        if not isinstance(message, Command) or type(message).__name__ in ROUTINE \
                or getattr(type(message), "audit", True) is False:
            return await next_handler()
        action, fields = action_name(message), _fields(message)
        try:
            result = await next_handler()
        except AuthorizationException:
            await self._audit.record(action, _target(fields), "denied", detail=fields)
            raise
        except CommonException as exc:
            await self._audit.record(action, _target(fields), "failed", detail=fields, error=str(exc.detail))
            raise
        except Exception as exc:
            await self._audit.record(action, _target(fields), "failed", detail=fields, error=type(exc).__name__)
            raise
        await self._audit.record(action, _target(fields), "ok", detail=fields)
        scope = try_scope()
        if self._notifier and scope and action in ALERT_OWNERS:
            who = scope.email or "Someone"
            await self._notifier.notify_owners(scope.workspace_id, "info", ALERT_OWNERS[action],
                                               f"{who}: {action.replace('_', ' ')} {_target(fields)}".strip(),
                                               "#/settings", exclude_user=scope.user_id)
        return result
