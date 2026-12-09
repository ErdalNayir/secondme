"""Brain use cases: chat, tool catalog, builder."""

from dataclasses import dataclass

from corewishlib.cqrs import Command, Query
from corewishlib.validation import Validator

from secondme.application.brain.builder import Builder
from secondme.application.brain.runtime import BrainRuntime


@dataclass(slots=True)
class ChatCommand(Command):
    message: str
    conversation_id: str | None = None
    web: bool = False  # search the web first and answer from the results


class ChatCommandValidator(Validator):
    def __init__(self):
        super().__init__()
        self.rule_for("message", lambda c: c.message).not_empty().max_length(20000)


class ChatHandler:
    def __init__(self, runtime: BrainRuntime):
        self._runtime = runtime

    async def handle(self, command: ChatCommand) -> dict:
        return await self._runtime.chat(command.message, command.conversation_id, web=command.web)


@dataclass(slots=True)
class ListToolsQuery(Query):
    pass


class ListToolsHandler:
    def __init__(self, runtime: BrainRuntime):
        self._runtime = runtime

    async def handle(self, query: ListToolsQuery) -> list[dict]:
        return await self._runtime.tool_catalog_all()


@dataclass(slots=True)
class GenerateBlueprintCommand(Command):
    description: str


class GenerateBlueprintCommandValidator(Validator):
    def __init__(self):
        super().__init__()
        self.rule_for("description", lambda c: c.description).not_empty().max_length(8000)


class GenerateBlueprintHandler:
    def __init__(self, builder: Builder):
        self._builder = builder

    async def handle(self, command: GenerateBlueprintCommand) -> dict:
        return await self._builder.generate(command.description)


@dataclass(slots=True)
class ApplyBlueprintCommand(Command):
    blueprint: dict


class ApplyBlueprintHandler:
    def __init__(self, builder: Builder):
        self._builder = builder

    async def handle(self, command: ApplyBlueprintCommand) -> dict:
        return await self._builder.apply(command.blueprint)
