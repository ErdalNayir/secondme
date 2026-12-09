"""Set-audit-retention use case: how many days the workspace keeps its audit log (default 3)."""

from dataclasses import dataclass
from typing import ClassVar

from corewishlib.cqrs import Command
from corewishlib.exceptions import BusinessException

from secondme.application.audit.service import RETENTION_CHOICES
from secondme.application.common.interfaces import ISettingsStore


@dataclass(slots=True)
class SetAuditRetentionCommand(Command):
    owner_only: ClassVar[bool] = True
    days: int


class SetAuditRetentionHandler:
    def __init__(self, store: ISettingsStore):
        self._store = store

    async def handle(self, command: SetAuditRetentionCommand) -> dict:
        if command.days not in RETENTION_CHOICES:
            raise BusinessException(f"Choose one of {', '.join(map(str, RETENTION_CHOICES))} days")
        self._store.update({"audit_retention_days": command.days})
        return {"retention_days": command.days}
