"""Delete-watch use case."""

from dataclasses import dataclass

from corewishlib.cqrs import Command

from secondme.application.automation.watches import WatchService


@dataclass(slots=True)
class DeleteWatchCommand(Command):
    watch_id: str


class DeleteWatchHandler:
    def __init__(self, watches: WatchService):
        self._watches = watches

    async def handle(self, command: DeleteWatchCommand) -> dict:
        await self._watches.delete(command.watch_id)
        return {"deleted": command.watch_id}
