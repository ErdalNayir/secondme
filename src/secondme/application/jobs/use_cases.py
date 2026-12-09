"""Job use cases: start a run in the background, read its live progress, cancel it."""

from dataclasses import dataclass

from corewishlib.cqrs import Command, Query
from corewishlib.exceptions import BusinessException, NotFoundException
from corewishlib.validation import Validator

from secondme.application.common.scope import current_scope
from secondme.application.common.views import to_view
from secondme.application.jobs.service import JobService
from secondme.domain.repositories import AgentRepository, SkillRepository, TeamRepository

RUN_KINDS = ("team_run", "agent_run", "skill_run")


@dataclass(slots=True)
class StartRunCommand(Command):
    kind: str  # team_run | agent_run | skill_run
    target_id: str
    input: str
    workdir: str = ""
    runner_id: str = ""  # run worker agents on this computer of yours


class StartRunCommandValidator(Validator):
    def __init__(self):
        super().__init__()
        self.rule_for("kind", lambda c: c.kind).is_in(RUN_KINDS)
        self.rule_for("input", lambda c: c.input).max_length(20000)


class StartRunHandler:
    def __init__(self, jobs: JobService, teams: TeamRepository, agents: AgentRepository, skills: SkillRepository):
        self._jobs = jobs
        self._repos = {"team_run": teams, "agent_run": agents, "skill_run": skills}

    async def handle(self, command: StartRunCommand) -> dict:
        target = await self._repos[command.kind].get_by_id(command.target_id)
        if target is None:
            raise NotFoundException("Not found")
        if command.kind != "skill_run" and not command.input.strip():
            raise BusinessException("Describe the task first")
        if command.runner_id:
            await self._jobs.own_runner(command.runner_id, current_scope().user_id)
        job = await self._jobs.create(command.kind, f"{target.name}: {command.input[:120]}", {
            "target_id": target.id, "input": command.input, "workdir": command.workdir.strip(),
            "runner_id": command.runner_id,
        })
        return job_view(job)


@dataclass(slots=True)
class GetJobQuery(Query):
    job_id: str
    since: int = 0  # only events after this index (incremental polling)


class GetJobHandler:
    def __init__(self, jobs: JobService):
        self._jobs = jobs

    async def handle(self, query: GetJobQuery) -> dict:
        return job_view(await self._jobs.get(query.job_id), since=query.since)


@dataclass(slots=True)
class ListJobsQuery(Query):
    limit: int = 30


class ListJobsHandler:
    def __init__(self, jobs: JobService):
        self._jobs = jobs

    async def handle(self, query: ListJobsQuery) -> list[dict]:
        return [job_view(j, include_result=False) for j in await self._jobs.list(query.limit) if j.kind != "worker_task"]


@dataclass(slots=True)
class CancelJobCommand(Command):
    job_id: str


class CancelJobHandler:
    def __init__(self, jobs: JobService):
        self._jobs = jobs

    async def handle(self, command: CancelJobCommand) -> dict:
        return job_view(await self._jobs.cancel(command.job_id))


def job_view(job, since: int = 0, include_result: bool = True) -> dict:
    data = to_view(job, exclude=("events", "result", "payload"))
    data["events"] = job.events[since:]
    data["event_count"] = len(job.events)
    data["payload"] = {k: v for k, v in job.payload.items() if k in ("target_id", "input", "workdir", "runner_id")}
    if include_result:
        data["result"] = job.result
    return data
