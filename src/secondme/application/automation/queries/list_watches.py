"""List-watches use case: your alarms."""

from dataclasses import dataclass

from corewishlib.cqrs import Query

from secondme.application.automation.views import watch_view
from secondme.application.automation.watches import WatchService


@dataclass(slots=True)
class ListWatchesQuery(Query):
    pass


class ListWatchesHandler:
    def __init__(self, watches: WatchService):
        self._watches = watches

    async def handle(self, query: ListWatchesQuery) -> dict:
        return {"items": [watch_view(w) for w in await self._watches.mine()]}
