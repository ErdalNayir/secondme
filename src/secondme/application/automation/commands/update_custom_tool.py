"""Update-custom-tool use case: enable / disable, describe, reconfigure."""

from dataclasses import dataclass

from corewishlib.cqrs import Command

from secondme.application.automation.custom_tools import CustomToolService
from secondme.application.automation.views import custom_tool_view


@dataclass(slots=True)
class UpdateCustomToolCommand(Command):
    tool_id: str
    enabled: bool | None = None
    description: str | None = None
    config: dict | None = None
    secret: str | None = None


class UpdateCustomToolHandler:
    def __init__(self, tools: CustomToolService):
        self._tools = tools

    async def handle(self, command: UpdateCustomToolCommand) -> dict:
        tool = await self._tools.update(command.tool_id, command.enabled, command.description, command.config, command.secret)
        return custom_tool_view(tool)
