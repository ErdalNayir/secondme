"""Skills use cases: create / update / delete / list / run."""

from dataclasses import dataclass, field
from uuid import uuid4

from corewishlib.cqrs import Command, Query
from corewishlib.exceptions import ConflictException, NotFoundException
from corewishlib.validation import Validator

from secondme.application.brain.runtime import ORCHESTRATION_TOOLS, BrainRuntime
from secondme.application.common.text import normalize_tags
from secondme.application.common.views import to_view
from secondme.domain.entities import Skill
from secondme.domain.repositories import SkillRepository


def _clean_tools(tools: list[str]) -> list[str]:
    return [t for t in tools if t not in ORCHESTRATION_TOOLS]


@dataclass(slots=True)
class CreateSkillCommand(Command):
    name: str
    description: str
    instructions: str
    triggers: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    provider_id: str = ""
    source: str = ""


class CreateSkillCommandValidator(Validator):
    def __init__(self):
        super().__init__()
        self.rule_for("name", lambda c: c.name).not_empty().max_length(120)
        self.rule_for("instructions", lambda c: c.instructions).not_empty()


class CreateSkillHandler:
    def __init__(self, skills: SkillRepository):
        self._skills = skills

    async def handle(self, command: CreateSkillCommand) -> dict:
        if await self._skills.get_by_name(command.name):
            raise ConflictException(f"A skill named '{command.name}' already exists")
        skill = Skill(
            id=str(uuid4()), name=command.name.strip(), description=command.description,
            instructions=command.instructions, triggers=normalize_tags(command.triggers),
            tools=_clean_tools(command.tools), provider_id=command.provider_id, source=command.source[:32],
        )
        return to_view(await self._skills.add(skill))


@dataclass(slots=True)
class UpdateSkillCommand(Command):
    skill_id: str
    changes: dict


class UpdateSkillHandler:
    def __init__(self, skills: SkillRepository):
        self._skills = skills

    async def handle(self, command: UpdateSkillCommand) -> dict:
        skill = await self._skills.get_by_id(command.skill_id)
        if skill is None:
            raise NotFoundException("Skill not found")
        for key in ("name", "description", "instructions", "triggers", "tools", "provider_id"):
            value = command.changes.get(key)
            if value is not None:
                if key == "triggers":
                    value = normalize_tags(value)
                elif key == "tools":
                    value = _clean_tools(value)
                setattr(skill, key, value)
        return to_view(await self._skills.update(skill))


@dataclass(slots=True)
class DeleteSkillCommand(Command):
    skill_id: str


class DeleteSkillHandler:
    def __init__(self, skills: SkillRepository):
        self._skills = skills

    async def handle(self, command: DeleteSkillCommand) -> bool:
        if not await self._skills.delete(command.skill_id):
            raise NotFoundException("Skill not found")
        return True


@dataclass(slots=True)
class ListSkillsQuery(Query):
    pass


class ListSkillsHandler:
    def __init__(self, skills: SkillRepository):
        self._skills = skills

    async def handle(self, query: ListSkillsQuery) -> list[dict]:
        return [to_view(s) for s in await self._skills.list_all()]


@dataclass(slots=True)
class RunSkillCommand(Command):
    skill_id: str
    input: str = ""


class RunSkillHandler:
    def __init__(self, skills: SkillRepository, runtime: BrainRuntime):
        self._skills = skills
        self._runtime = runtime

    async def handle(self, command: RunSkillCommand) -> dict:
        skill = await self._skills.get_by_id(command.skill_id)
        if skill is None:
            raise NotFoundException("Skill not found")
        return (await self._runtime.run_skill(skill, command.input)).to_dict()
