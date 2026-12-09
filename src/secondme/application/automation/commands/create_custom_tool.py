"""Create-custom-tool use case: add a tool without changing SecondMe's code (Python, HTTP API, MCP server)."""

from dataclasses import dataclass, field

from corewishlib.cqrs import Command

from secondme.application.automation.custom_tools import CustomToolService
from secondme.application.automation.views import custom_tool_view


@dataclass(slots=True)
class CreateCustomToolCommand(Command):
    kind: str
    name: str
    description: str = ""
    scope: str = "personal"
    config: dict = field(default_factory=dict)
    secret: str = ""


class CreateCustomToolHandler:
    def __init__(self, tools: CustomToolService):
        self._tools = tools

    async def handle(self, command: CreateCustomToolCommand) -> dict:
        tool = await self._tools.create(command.kind, command.name, command.description, command.config,
                                        command.secret, command.scope)
        return custom_tool_view(tool)
