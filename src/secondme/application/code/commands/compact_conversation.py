"""Compact-conversation use case: replace a long coding chat with a summary to free context (/compact)."""

from dataclasses import dataclass
from typing import ClassVar

from corewishlib.cqrs import Command

from secondme.application.code.assistant import CodeAssistant


@dataclass(slots=True)
class CompactConversationCommand(Command):
    audit: ClassVar[bool] = False  # housekeeping of the person's own chat
    conversation_id: str


class CompactConversationHandler:
    def __init__(self, assistant: CodeAssistant):
        self._assistant = assistant

    async def handle(self, command: CompactConversationCommand) -> dict:
        return await self._assistant.compact(command.conversation_id)
