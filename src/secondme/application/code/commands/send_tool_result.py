"""Send-tool-result use case: the editor answers a tool call of a running code chat."""

from dataclasses import dataclass
from typing import ClassVar

from corewishlib.cqrs import Command

from secondme.application.code.editor import EditorBridge


@dataclass(slots=True)
class SendToolResultCommand(Command):
    personal: ClassVar[bool] = True  # answers the person's own running chat
    audit: ClassVar[bool] = False  # many per chat; the chat itself is audited
    call_id: str
    result: str = ""
    is_error: bool = False


class SendToolResultHandler:
    def __init__(self, bridge: EditorBridge):
        self._bridge = bridge

    async def handle(self, command: SendToolResultCommand) -> dict:
        self._bridge.answer(command.call_id, command.result, command.is_error)
        return {"call_id": command.call_id}
