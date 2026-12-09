"""Set-watch-active use case: pause or resume a watch."""

from dataclasses import dataclass

from corewishlib.cqrs import Command

from secondme.application.automation.views import watch_view
from secondme.application.automation.watches import WatchService


@dataclass(slots=True)
class SetWatchActiveCommand(Command):
    watch_id: str
    active: bool


class SetWatchActiveHandler:
    def __init__(self, watches: WatchService):
        self._watches = watches

    async def handle(self, command: SetWatchActiveCommand) -> dict:
        return watch_view(await self._watches.set_active(command.watch_id, command.active))
