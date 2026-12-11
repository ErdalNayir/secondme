"""Disconnect-host-runner use case: stop running the shared server's worker agents on this computer."""

from dataclasses import dataclass
from typing import ClassVar

from corewishlib.cqrs import Command

from secondme.application.common.interfaces import IHostRunner


@dataclass(slots=True)
class DisconnectHostRunnerCommand(Command):
    local_only: ClassVar[bool] = True


class DisconnectHostRunnerHandler:
    def __init__(self, host_runner: IHostRunner):
        self._host_runner = host_runner

    async def handle(self, command: DisconnectHostRunnerCommand) -> dict:
        return self._host_runner.disconnect()
