"""Get-host-runner use case: is this computer running a shared server's worker agents, and for which server."""

from dataclasses import dataclass

from corewishlib.cqrs import Query

from secondme.application.common.interfaces import IHostRunner


@dataclass(slots=True)
class GetHostRunnerQuery(Query):
    pass


class GetHostRunnerHandler:
    def __init__(self, host_runner: IHostRunner):
        self._host_runner = host_runner

    async def handle(self, query: GetHostRunnerQuery) -> dict:
        return self._host_runner.status()
