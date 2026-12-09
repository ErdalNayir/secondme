"""Create-watch use case: "tell me when ..." — checked in the background, alerts on new items."""

from dataclasses import dataclass

from corewishlib.cqrs import Command

from secondme.application.automation.views import watch_view
from secondme.application.automation.watches import WatchService


@dataclass(slots=True)
class CreateWatchCommand(Command):
    kind: str
    label: str = ""
    query: str = ""
    connection: str = ""


class CreateWatchHandler:
    def __init__(self, watches: WatchService):
        self._watches = watches

    async def handle(self, command: CreateWatchCommand) -> dict:
        watch = await self._watches.create(command.kind, command.label, command.query, command.connection)
        return watch_view(watch)
