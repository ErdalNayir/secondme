"""Connect-host-runner use case: sign in to a shared server once; from then on this computer runs its worker agents."""

from dataclasses import dataclass
from typing import ClassVar

from corewishlib.cqrs import Command
from corewishlib.exceptions import BusinessException

from secondme.application.common.interfaces import IHostRunner


@dataclass(slots=True)
class ConnectHostRunnerCommand(Command):
    local_only: ClassVar[bool] = True  # about this computer: refused on a shared server
    server: str
    email: str = ""
    password: str = ""
    token: str = ""


class ConnectHostRunnerHandler:
    def __init__(self, host_runner: IHostRunner):
        self._host_runner = host_runner

    async def handle(self, command: ConnectHostRunnerCommand) -> dict:
        if not command.token and not (command.email and command.password):
            raise BusinessException("Enter your email and password, or an access token")
        try:
            return await self._host_runner.connect(command.server, command.email, command.password, command.token)
        except ValueError as exc:
            raise BusinessException(str(exc)) from exc
