"""AuditLog — append-only record of configuration and security changes.

Who (user + email), what (action + target), result (ok / denied / failed), from where (IP),
in which workspace. Secrets never enter it: anything that looks like a key, token, password,
certificate or long content is redacted.
"""

from __future__ import annotations

import re
from uuid import uuid4

from loguru import logger

from secondme.application.common.scope import current_ip, try_scope
from secondme.domain.entities import AuditEvent
from secondme.domain.repositories import AuditRepository

SYSTEM_WORKSPACE = ""  # admin actions (users) live outside any workspace
DEFAULT_RETENTION_DAYS = 3
RETENTION_CHOICES = (1, 3, 7, 14, 30, 90, 365)
_SECRET = re.compile(r"key|token|secret|password|passwd|pem|credential|content|instructions|text|body|input", re.I)


def redact(value, depth: int = 0):
    """Keep short, non-secret values only."""
    if isinstance(value, dict):
        if depth > 1:
            return "…"
        return {k: ("[redacted]" if _SECRET.search(str(k)) else redact(v, depth + 1)) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [redact(v, depth + 1) for v in list(value)[:10]]
    if isinstance(value, str):
        return value[:160]
    if value is None or isinstance(value, bool | int | float):
        return value
    return str(value)[:160]


class AuditLog:
    def __init__(self, repository: AuditRepository):
        self._repository = repository

    async def record(self, action: str, target: str = "", outcome: str = "ok", *, workspace_id: str | None = None,
                     actor_id: str = "", actor_email: str = "", detail: dict | None = None, **more) -> None:
        """Never raises: an audit failure must not break the action (it is logged instead).
        `detail` (any keys, e.g. a command's fields) and keyword extras are merged and redacted."""
        detail = {**(detail or {}), **more}
        scope = try_scope()
        event = AuditEvent(
            id=str(uuid4()), action=action[:64], target=str(target or "")[:300], outcome=outcome,
            detail=redact(detail), actor_id=actor_id or (scope.user_id if scope else ""),
            actor_email=actor_email or (scope.email if scope else ""), ip=current_ip(),
            workspace_id=workspace_id if workspace_id is not None else (scope.workspace_id if scope else SYSTEM_WORKSPACE),
        )
        try:
            await self._repository.add(event)
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning(f"Could not write audit event '{action}': {exc}")

    async def page(self, workspace_id: str, page: int, page_size: int, action: str = "", outcome: str = "",
                   actor: str = "") -> dict:
        size = max(1, min(page_size, 100))
        events, total = await self._repository.page(workspace_id, max(page, 1), size, action, outcome, actor)
        return {"items": events, "total": total, "page": max(page, 1), "page_size": size,
                "pages": max(1, -(-total // size))}


    async def purge(self, default_days: int = DEFAULT_RETENTION_DAYS, system_days: int = DEFAULT_RETENTION_DAYS) -> int:
        """Drop events older than each workspace's retention. Runs periodically (container)."""
        return await self._repository.purge(default_days, system_days)
