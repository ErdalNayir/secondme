"""List-files use case: your uploaded and generated files."""

from dataclasses import dataclass

from corewishlib.cqrs import Query

from secondme.application.common.interfaces import ICodeRunner
from secondme.application.common.scope import current_scope


@dataclass(slots=True)
class ListFilesQuery(Query):
    pass


class ListFilesHandler:
    def __init__(self, runner: ICodeRunner):
        self._runner = runner

    async def handle(self, query: ListFilesQuery) -> dict:
        scope = current_scope()
        return {"items": self._runner.list(scope.workspace_id, scope.user_id), "code_enabled": self._runner.enabled}
