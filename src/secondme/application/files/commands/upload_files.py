"""Upload-files use case: put files in your folder so the brain can read and analyse them."""

from dataclasses import dataclass, field
from typing import ClassVar

from corewishlib.cqrs import Command
from corewishlib.exceptions import BusinessException

from secondme.application.common.interfaces import ICodeRunner
from secondme.application.common.scope import current_scope


@dataclass(slots=True)
class UploadFilesCommand(Command):
    personal: ClassVar[bool] = True  # your own folder
    files: list[tuple[str, bytes]] = field(default_factory=list)


class UploadFilesHandler:
    def __init__(self, runner: ICodeRunner):
        self._runner = runner

    async def handle(self, command: UploadFilesCommand) -> dict:
        scope = current_scope()
        saved = []
        for name, data in command.files[:20]:
            try:
                saved.append(self._runner.save(scope.workspace_id, scope.user_id, name, data))
            except ValueError as exc:
                raise BusinessException(str(exc)) from exc
        return {"items": saved}
