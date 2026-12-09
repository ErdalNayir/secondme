"""Stop-server use case: quit the background server (MCP clients and hooks restart it when needed)."""

from dataclasses import dataclass
from typing import ClassVar

from corewishlib.cqrs import Command
from corewishlib.exceptions import AuthorizationException, BusinessException

from secondme.application.common.interfaces import IBackgroundService
from secondme.application.common.scope import current_scope


@dataclass(slots=True)
class StopServerCommand(Command):
    local_only: ClassVar[bool] = True


class StopServerHandler:
    def __init__(self, background: IBackgroundService):
        self._background = background

    async def handle(self, command: StopServerCommand) -> dict:
        if not current_scope().is_admin:
            raise AuthorizationException("Only the computer's admin account can stop SecondMe")
        if not self._background.stop():
            raise BusinessException("This SecondMe isn't the background server: close its window or console instead")
        return {"stopping": True}
