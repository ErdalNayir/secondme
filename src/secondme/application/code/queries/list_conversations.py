"""List-conversations use case: the person's saved VS Code chats (session history), newest first."""

from dataclasses import dataclass

from corewishlib.cqrs import Query

from secondme.application.code.assistant import CodeAssistant


@dataclass(slots=True)
class ListConversationsQuery(Query):
    pass


class ListConversationsHandler:
    def __init__(self, assistant: CodeAssistant):
        self._assistant = assistant

    async def handle(self, query: ListConversationsQuery) -> list[dict]:
        return self._assistant.list_chats()
