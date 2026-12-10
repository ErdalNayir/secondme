"""Get-location use case: the newest known location of the signed-in user."""

from dataclasses import dataclass

from corewishlib.cqrs import Query

from secondme.application.common.interfaces import ILocationService
from secondme.application.common.scope import current_scope


@dataclass(slots=True)
class GetLocationQuery(Query):
    pass


class GetLocationHandler:
    def __init__(self, location: ILocationService):
        self._location = location

    async def handle(self, query: GetLocationQuery) -> dict:
        return {"location": self._location.current(current_scope().user_id)}
