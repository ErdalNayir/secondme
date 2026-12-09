"""Set-autostart use case: start SecondMe in the background when this OS user logs in."""

from dataclasses import dataclass
from typing import ClassVar

from corewishlib.cqrs import Command
from corewishlib.exceptions import AuthorizationException

from secondme.application.activity.log import ActivityLog
from secondme.application.common.interfaces import IBackgroundService
from secondme.application.common.scope import current_scope


@dataclass(slots=True)
class SetAutostartCommand(Command):
    local_only: ClassVar[bool] = True  # changes this computer's login items
    enabled: bool


class SetAutostartHandler:
    def __init__(self, background: IBackgroundService, activity: ActivityLog):
        self._background = background
        self._activity = activity

    async def handle(self, command: SetAutostartCommand) -> dict:
        if not current_scope().is_admin:
            raise AuthorizationException("Only the computer's admin account can change start at login")
        status = self._background.set_autostart(command.enabled)
        await self._activity.record("autostart_" + ("on" if command.enabled else "off"), "Start at login")
        return status
