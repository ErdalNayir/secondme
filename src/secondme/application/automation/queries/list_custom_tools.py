"""List-custom-tools use case: the tools you and your workspace added."""

from dataclasses import dataclass

from corewishlib.cqrs import Query

from secondme.application.automation.custom_tools import CustomToolService
from secondme.application.automation.views import custom_tool_view


@dataclass(slots=True)
class ListCustomToolsQuery(Query):
    pass


class ListCustomToolsHandler:
    def __init__(self, tools: CustomToolService):
        self._tools = tools

    async def handle(self, query: ListCustomToolsQuery) -> dict:
        return {"items": [custom_tool_view(t) for t in await self._tools.visible()]}
