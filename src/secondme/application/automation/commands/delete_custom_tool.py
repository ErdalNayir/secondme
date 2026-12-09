"""Delete-custom-tool use case."""

from dataclasses import dataclass

from corewishlib.cqrs import Command

from secondme.application.automation.custom_tools import CustomToolService


@dataclass(slots=True)
class DeleteCustomToolCommand(Command):
    tool_id: str


class DeleteCustomToolHandler:
    def __init__(self, tools: CustomToolService):
        self._tools = tools

    async def handle(self, command: DeleteCustomToolCommand) -> dict:
        await self._tools.delete(command.tool_id)
        return {"deleted": command.tool_id}
