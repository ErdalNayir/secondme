"""Teams use cases: create / update / delete / list / run / run history."""

from dataclasses import dataclass, field
from uuid import uuid4

from corewishlib.cqrs import Command, Query
from corewishlib.exceptions import BusinessException, ConflictException, NotFoundException
from corewishlib.validation import Validator

from secondme.application.brain.runtime import BrainRuntime
from secondme.application.common.views import to_view
from secondme.domain.entities import Team
from secondme.domain.entities.team import TEAM_MODES
from secondme.domain.repositories import ActivityRepository, TeamRepository


@dataclass(slots=True)
class CreateTeamCommand(Command):
    name: str
    goal: str
    mode: str
    member_ids: list[str] = field(default_factory=list)
    supervisor_id: str = ""
    rounds: int = 2


class CreateTeamCommandValidator(Validator):
    def __init__(self):
        super().__init__()
        self.rule_for("name", lambda c: c.name).not_empty().max_length(120)
        self.rule_for("mode", lambda c: c.mode).is_in(TEAM_MODES)
        self.rule_for("rounds", lambda c: c.rounds).between(1, 5)


class CreateTeamHandler:
    def __init__(self, teams: TeamRepository):
        self._teams = teams

    async def handle(self, command: CreateTeamCommand) -> dict:
        if await self._teams.get_by_name(command.name):
            raise ConflictException(f"A team named '{command.name}' already exists")
        team = Team(
            id=str(uuid4()), name=command.name.strip(), goal=command.goal, mode=command.mode,
            member_ids=command.member_ids, supervisor_id=command.supervisor_id, rounds=command.rounds,
        )
        return to_view(await self._teams.add(team))


@dataclass(slots=True)
class UpdateTeamCommand(Command):
    team_id: str
    changes: dict


class UpdateTeamHandler:
    def __init__(self, teams: TeamRepository):
        self._teams = teams

    async def handle(self, command: UpdateTeamCommand) -> dict:
        team = await self._teams.get_by_id(command.team_id)
        if team is None:
            raise NotFoundException("Team not found")
        if command.changes.get("mode") and command.changes["mode"] not in TEAM_MODES:
            raise BusinessException(f"mode must be one of {', '.join(TEAM_MODES)}")
        for key in ("name", "goal", "mode", "member_ids", "supervisor_id", "rounds"):
            if command.changes.get(key) is not None:
                setattr(team, key, command.changes[key])
        return to_view(await self._teams.update(team))


@dataclass(slots=True)
class DeleteTeamCommand(Command):
    team_id: str


class DeleteTeamHandler:
    def __init__(self, teams: TeamRepository):
        self._teams = teams

    async def handle(self, command: DeleteTeamCommand) -> bool:
        if not await self._teams.delete(command.team_id):
            raise NotFoundException("Team not found")
        return True


@dataclass(slots=True)
class ListTeamsQuery(Query):
    pass


class ListTeamsHandler:
    def __init__(self, teams: TeamRepository):
        self._teams = teams

    async def handle(self, query: ListTeamsQuery) -> list[dict]:
        return [to_view(t) for t in await self._teams.list_all()]


@dataclass(slots=True)
class RunTeamCommand(Command):
    team_id: str
    task: str
    workdir: str = ""


class RunTeamCommandValidator(Validator):
    def __init__(self):
        super().__init__()
        self.rule_for("task", lambda c: c.task).not_empty()


class RunTeamHandler:
    def __init__(self, teams: TeamRepository, runtime: BrainRuntime):
        self._teams = teams
        self._runtime = runtime

    async def handle(self, command: RunTeamCommand) -> dict:
        team = await self._teams.get_by_id(command.team_id)
        if team is None:
            raise NotFoundException("Team not found")
        if not team.member_ids:
            raise BusinessException("Add at least one agent to the team first")
        return (await self._runtime.run_team(team, command.task, command.workdir)).to_dict()


@dataclass(slots=True)
class ListTeamRunsQuery(Query):
    team_id: str = ""
    limit: int = 20


class ListTeamRunsHandler:
    def __init__(self, activity: ActivityRepository):
        self._activity = activity

    async def handle(self, query: ListTeamRunsQuery) -> list[dict]:
        runs = await self._activity.list_recent(limit=200, kind="team_run")
        if query.team_id:
            runs = [r for r in runs if r.detail.get("team_id") == query.team_id]
        return [to_view(r) for r in runs[: query.limit]]
