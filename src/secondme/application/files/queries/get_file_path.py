"""Get-file-path use case: where one of your files is (for download / showing a chart)."""

from dataclasses import dataclass

from corewishlib.cqrs import Query
from corewishlib.exceptions import NotFoundException

from secondme.application.common.interfaces import ICodeRunner
from secondme.application.common.scope import current_scope


@dataclass(slots=True)
class GetFilePathQuery(Query):
    name: str


class GetFilePathHandler:
    def __init__(self, runner: ICodeRunner):
        self._runner = runner

    async def handle(self, query: GetFilePathQuery):
        scope = current_scope()
        try:
            return self._runner.path(scope.workspace_id, scope.user_id, query.name)
        except FileNotFoundError as exc:
            raise NotFoundException("File not found") from exc
