"""Code-chat use case: the VS Code extension sends a request; the assistant works on the project through the editor."""

from dataclasses import dataclass

from corewishlib.cqrs import Command
from corewishlib.validation import Validator

from secondme.application.code.assistant import CodeAssistant


@dataclass(slots=True)
class CodeChatCommand(Command):
    message: str
    conversation_id: str | None = None
    project: str = ""
    context: str = ""


class CodeChatCommandValidator(Validator):
    def __init__(self):
        super().__init__()
        self.rule_for("message", lambda c: c.message).not_empty().max_length(20000)


class CodeChatHandler:
    def __init__(self, assistant: CodeAssistant):
        self._assistant = assistant

    async def handle(self, command: CodeChatCommand) -> dict:
        return await self._assistant.chat(command.message, command.conversation_id, command.project, command.context)
