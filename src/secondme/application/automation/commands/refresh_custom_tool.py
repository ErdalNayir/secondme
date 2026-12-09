"""Refresh-custom-tool use case: re-read an MCP server's tool list."""

from dataclasses import dataclass

from corewishlib.cqrs import Command

from secondme.application.automation.custom_tools import CustomToolService
from secondme.application.automation.views import custom_tool_view


@dataclass(slots=True)
class RefreshCustomToolCommand(Command):
    tool_id: str


class RefreshCustomToolHandler:
    def __init__(self, tools: CustomToolService):
        self._tools = tools

    async def handle(self, command: RefreshCustomToolCommand) -> dict:
        return custom_tool_view(await self._tools.refresh(command.tool_id))
