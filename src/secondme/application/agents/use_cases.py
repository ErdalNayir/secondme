"""Agents use cases: create / update / delete / list / run."""

from dataclasses import dataclass, field
from uuid import uuid4

from corewishlib.cqrs import Command, Query
from corewishlib.exceptions import ConflictException, NotFoundException
from corewishlib.validation import Validator

from secondme.application.brain.runtime import ORCHESTRATION_TOOLS, BrainRuntime
from secondme.application.common.views import to_view
from secondme.domain.entities import AgentProfile
from secondme.domain.entities.agent_profile import WORKER_TYPES
from secondme.domain.repositories import AgentRepository, TeamRepository


@dataclass(slots=True)
class CreateAgentCommand(Command):
    name: str
    role: str
    system_prompt: str = ""
    skill_ids: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    provider_id: str = ""
    worker: str = ""
    worker_config: dict = field(default_factory=dict)


class CreateAgentCommandValidator(Validator):
    def __init__(self):
        super().__init__()
        self.rule_for("name", lambda c: c.name).not_empty().max_length(120)
        self.rule_for("role", lambda c: c.role).not_empty().max_length(500)
        self.rule_for("worker", lambda c: c.worker).is_in(WORKER_TYPES)


class CreateAgentHandler:
    def __init__(self, agents: AgentRepository):
        self._agents = agents

    async def handle(self, command: CreateAgentCommand) -> dict:
        if await self._agents.get_by_name(command.name):
            raise ConflictException(f"An agent named '{command.name}' already exists")
        agent = AgentProfile(
            id=str(uuid4()), name=command.name.strip(), role=command.role, system_prompt=command.system_prompt,
            skill_ids=command.skill_ids, tools=[t for t in command.tools if t not in ORCHESTRATION_TOOLS],
            provider_id=command.provider_id, worker=command.worker, worker_config=command.worker_config,
        )
        return to_view(await self._agents.add(agent))


@dataclass(slots=True)
class UpdateAgentCommand(Command):
    agent_id: str
    changes: dict


class UpdateAgentHandler:
    def __init__(self, agents: AgentRepository):
        self._agents = agents

    async def handle(self, command: UpdateAgentCommand) -> dict:
        agent = await self._agents.get_by_id(command.agent_id)
        if agent is None:
            raise NotFoundException("Agent not found")
        if command.changes.get("worker") not in (None, *WORKER_TYPES):
            raise ValueError(f"worker must be one of {WORKER_TYPES}")
        for key in ("name", "role", "system_prompt", "skill_ids", "tools", "provider_id", "worker", "worker_config"):
            value = command.changes.get(key)
            if value is not None:
                setattr(agent, key, [t for t in value if t not in ORCHESTRATION_TOOLS] if key == "tools" else value)
        return to_view(await self._agents.update(agent))


@dataclass(slots=True)
class DeleteAgentCommand(Command):
    agent_id: str


class DeleteAgentHandler:
    def __init__(self, agents: AgentRepository, teams: TeamRepository):
        self._agents = agents
        self._teams = teams

    async def handle(self, command: DeleteAgentCommand) -> bool:
        if not await self._agents.delete(command.agent_id):
            raise NotFoundException("Agent not found")
        # Keep teams consistent: drop the agent from every team it was in.
        for team in await self._teams.list_all():
            if command.agent_id in team.member_ids or team.supervisor_id == command.agent_id:
                team.member_ids = [m for m in team.member_ids if m != command.agent_id]
                team.supervisor_id = "" if team.supervisor_id == command.agent_id else team.supervisor_id
                await self._teams.update(team)
        return True


@dataclass(slots=True)
class ListAgentsQuery(Query):
    pass


class ListAgentsHandler:
    def __init__(self, agents: AgentRepository):
        self._agents = agents

    async def handle(self, query: ListAgentsQuery) -> list[dict]:
        return [to_view(a) for a in await self._agents.list_all()]


@dataclass(slots=True)
class RunAgentCommand(Command):
    agent_id: str
    prompt: str
    workdir: str = ""


class RunAgentCommandValidator(Validator):
    def __init__(self):
        super().__init__()
        self.rule_for("prompt", lambda c: c.prompt).not_empty()


class RunAgentHandler:
    def __init__(self, agents: AgentRepository, runtime: BrainRuntime):
        self._agents = agents
        self._runtime = runtime

    async def handle(self, command: RunAgentCommand) -> dict:
        agent = await self._agents.get_by_id(command.agent_id)
        if agent is None:
            raise NotFoundException("Agent not found")
        return (await self._runtime.run_agent(agent, command.prompt, command.workdir)).to_dict()
