"""List-audit-events use case: the workspace's audit log (owners), or the system log (admins)."""

from dataclasses import dataclass

from corewishlib.cqrs import Query
from corewishlib.exceptions import AuthorizationException

from secondme.application.audit.service import DEFAULT_RETENTION_DAYS, RETENTION_CHOICES, SYSTEM_WORKSPACE, AuditLog
from secondme.application.common.interfaces import ISettingsStore
from secondme.application.common.scope import current_scope
from secondme.application.common.views import to_view


@dataclass(slots=True)
class ListAuditEventsQuery(Query):
    page: int = 1
    page_size: int = 25
    action: str = ""
    outcome: str = ""
    system: bool = False  # admin-only: account management, not tied to a workspace
    actor: str = ""  # filter by the person's email


class ListAuditEventsHandler:
    def __init__(self, audit: AuditLog, store: ISettingsStore):
        self._audit = audit
        self._store = store
        self._system_days = DEFAULT_RETENTION_DAYS

    async def handle(self, query: ListAuditEventsQuery) -> dict:
        scope = current_scope()
        if query.system and not scope.is_admin:
            raise AuthorizationException("Only admins can see the system audit log")
        if not query.system and not (scope.is_owner or scope.is_admin):
            raise AuthorizationException("Only workspace owners can see the audit log")
        workspace = SYSTEM_WORKSPACE if query.system else scope.workspace_id
        page = await self._audit.page(workspace, query.page, query.page_size, query.action.strip(), query.outcome,
                                      query.actor.strip())
        page["items"] = [to_view(e) for e in page["items"]]
        page["retention_days"] = (self._store.get().get("audit_retention_days") if not query.system
                                  else self._system_days)
        page["retention_choices"] = list(RETENTION_CHOICES)
        page["can_change_retention"] = scope.is_owner and not query.system
        return page
