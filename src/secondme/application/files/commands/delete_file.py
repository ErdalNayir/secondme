"""Delete-file use case."""

from dataclasses import dataclass
from typing import ClassVar

from corewishlib.cqrs import Command
from corewishlib.exceptions import NotFoundException

from secondme.application.common.interfaces import ICodeRunner
from secondme.application.common.scope import current_scope


@dataclass(slots=True)
class DeleteFileCommand(Command):
    personal: ClassVar[bool] = True
    name: str


class DeleteFileHandler:
    def __init__(self, runner: ICodeRunner):
        self._runner = runner

    async def handle(self, command: DeleteFileCommand) -> dict:
        scope = current_scope()
        try:
            self._runner.delete(scope.workspace_id, scope.user_id, command.name)
        except FileNotFoundError as exc:
            raise NotFoundException("File not found") from exc
        return {"deleted": command.name}
