"""Add-message use case: the user sends a message while the coding chat is working; it joins the running task."""

from dataclasses import dataclass

from corewishlib.cqrs import Command

from secondme.application.code.assistant import CodeAssistant


@dataclass(slots=True)
class AddMessageCommand(Command):
    conversation_id: str
    message: str


class AddMessageHandler:
    def __init__(self, assistant: CodeAssistant):
        self._assistant = assistant

    async def handle(self, command: AddMessageCommand) -> dict:
        return self._assistant.add_message(command.conversation_id, command.message)
