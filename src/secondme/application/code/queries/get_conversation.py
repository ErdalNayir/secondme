"""Get-conversation use case: a saved VS Code chat with its messages, diffs and commands, to show and continue it."""

from dataclasses import dataclass

from corewishlib.cqrs import Query

from secondme.application.code.assistant import CodeAssistant


@dataclass(slots=True)
class GetConversationQuery(Query):
    conversation_id: str


class GetConversationHandler:
    def __init__(self, assistant: CodeAssistant):
        self._assistant = assistant

    async def handle(self, query: GetConversationQuery) -> dict:
        return self._assistant.open_chat(query.conversation_id)
