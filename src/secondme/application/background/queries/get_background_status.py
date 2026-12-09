"""Get-background-status use case: is SecondMe running in the background, does it start at login."""

from dataclasses import dataclass

from corewishlib.cqrs import Query
from corewishlib.exceptions import BusinessException

from secondme.application.common.interfaces import IBackgroundService


@dataclass(slots=True)
class GetBackgroundStatusQuery(Query):
    pass


class GetBackgroundStatusHandler:
    def __init__(self, background: IBackgroundService):
        self._background = background

    async def handle(self, query: GetBackgroundStatusQuery) -> dict:
        if not self._background.available:
            raise BusinessException("Not available on a shared server")
        return self._background.status()
