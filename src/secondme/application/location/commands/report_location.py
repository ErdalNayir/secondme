"""Report-location use case: the user's window sends the device's position (navigator.geolocation)."""

from dataclasses import dataclass
from typing import ClassVar

from corewishlib.cqrs import Command

from secondme.application.common.interfaces import ILocationService
from secondme.application.common.scope import current_scope


@dataclass(slots=True)
class ReportLocationCommand(Command):
    personal: ClassVar[bool] = True  # only the person's own location: viewers too
    audit: ClassVar[bool] = False  # sent every few minutes, not worth an audit event
    latitude: float
    longitude: float
    accuracy: float | None = None


class ReportLocationHandler:
    def __init__(self, location: ILocationService):
        self._location = location

    async def handle(self, command: ReportLocationCommand) -> dict:
        return await self._location.report(current_scope().user_id, command.latitude, command.longitude, command.accuracy)
