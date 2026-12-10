"""Refresh-location use case: read this computer's location now (Windows Location, else the IP address)."""

from dataclasses import dataclass
from typing import ClassVar

from corewishlib.cqrs import Command

from secondme.application.common.interfaces import ILocationService
from secondme.application.common.scope import current_scope


@dataclass(slots=True)
class RefreshLocationCommand(Command):
    personal: ClassVar[bool] = True
    audit: ClassVar[bool] = False


class RefreshLocationHandler:
    def __init__(self, location: ILocationService):
        self._location = location

    async def handle(self, command: RefreshLocationCommand) -> dict:
        await self._location.refresh()
        return {"location": self._location.current(current_scope().user_id)}
