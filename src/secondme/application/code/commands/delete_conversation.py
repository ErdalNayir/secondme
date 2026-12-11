"""Delete-conversation use case: remove a saved VS Code chat from the session history."""

from dataclasses import dataclass
from typing import ClassVar

from corewishlib.cqrs import Command

from secondme.application.code.assistant import CodeAssistant


@dataclass(slots=True)
class DeleteConversationCommand(Command):
    personal: ClassVar[bool] = True
    conversation_id: str


class DeleteConversationHandler:
    def __init__(self, assistant: CodeAssistant):
        self._assistant = assistant

    async def handle(self, command: DeleteConversationCommand) -> dict:
        return self._assistant.delete_chat(command.conversation_id)
