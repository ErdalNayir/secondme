"""Glue between the brain runtime and jobs: run kinds and remote worker dispatch."""

from __future__ import annotations

from dataclasses import asdict

from corewishlib.utils import utc_now_naive

from secondme.application.brain.runtime import BrainRuntime
from secondme.application.common import progress
from secondme.application.common.interfaces import IModelProvider, IWorkerRunner, WorkerResult
from secondme.application.common.scope import current_scope
from secondme.application.jobs.service import JobService
from secondme.domain.entities import AgentProfile, Job
from secondme.domain.entities.work import JOB_DONE
from secondme.domain.repositories import AgentRepository, RunnerRepository, SkillRepository, TeamRepository

RUNNER_ONLINE_SECONDS = 90


def register_run_handlers(jobs: JobService, runtime: BrainRuntime, teams: TeamRepository, agents: AgentRepository,
                          skills: SkillRepository) -> None:
    async def team_run(job: Job) -> dict:
        p = job.payload
        team = await teams.get_by_id(p["target_id"])
        return (await runtime.run_team(team, p["input"], p.get("workdir", ""), p.get("runner_id", ""))).to_dict()

    async def agent_run(job: Job) -> dict:
        p = job.payload
        agent = await agents.get_by_id(p["target_id"])
        return (await runtime.run_agent(agent, p["input"], p.get("workdir", ""), p.get("runner_id", ""))).to_dict()

    async def skill_run(job: Job) -> dict:
        p = job.payload
        skill = await skills.get_by_id(p["target_id"])
        progress.emit("step_start", f"Running {skill.name}…", agent=skill.name)
        return (await runtime.run_skill(skill, p["input"])).to_dict()

    jobs.register("team_run", team_run)
    jobs.register("agent_run", agent_run)
    jobs.register("skill_run", skill_run)


def make_remote_workers(jobs: JobService, runners: RunnerRepository, models: IModelProvider, workers: IWorkerRunner):
    """Send a worker step to the user's runner and wait for its result."""

    async def dispatch(member: AgentProfile, instruction: str, workdir: str, runner_id: str) -> WorkerResult:
        label = workers.label(member)
        runner = await runners.get_by_id(runner_id)
        seen = runner.last_seen_at if runner else None
        if seen is None or (utc_now_naive() - seen).total_seconds() > RUNNER_ONLINE_SECONDS:
            return WorkerResult(ok=False, label=label, output=f"Runner '{runner.name if runner else runner_id}' is offline — "
                                "start it with `secondme-client runner` on that computer")
        scope = current_scope()
        provider = models.provider_config(member.provider_id) if member.provider_id else None
        if provider:
            provider = dict(provider)
            # The built-in coder calls the LLM through the server (key stays there). CLI tools and
            # Claude Code need the key locally: only the workspace owner's runner may receive it.
            if member.worker == "coder" or not scope.is_owner:
                provider["api_key"] = ""
        profile = {k: v for k, v in asdict(member).items() if k not in ("created_at", "workspace_id", "created_by")}
        task = await jobs.create("worker_task", f"{member.name} → {runner.name}", {
            "profile": profile, "instruction": instruction, "workdir": workdir, "provider": provider,
            "workspace_id": scope.workspace_id, "label": label,
        }, runner_id=runner_id)
        progress.emit("runner", f"{member.name} sent to your runner “{runner.name}”", agent=member.name)
        timeout = int((member.worker_config or {}).get("timeout") or 900) + 120
        done = await jobs.wait_for(task.id, timeout)
        if done is not None and done.status == JOB_DONE:
            r = done.result
            return WorkerResult(ok=bool(r.get("ok", True)), output=str(r.get("output", "")), files=list(r.get("files") or []),
                                label=str(r.get("label") or label))
        return WorkerResult(ok=False, output=(done.error if done else "task lost") or "failed", label=label)

    return dispatch


def make_git_dispatch(jobs: JobService, runners: RunnerRepository):
    """Send a git task to the user's runner and wait. The credential is NOT in the task: the
    runner fetches it just in time (POST /runners/tasks/{id}/git-auth) for the remote it sees."""

    async def dispatch(task: dict, runner_id: str) -> dict:
        scope = current_scope()
        runner = await jobs.own_runner(runner_id, scope.user_id)
        seen = runner.last_seen_at
        if seen is None or (utc_now_naive() - seen).total_seconds() > RUNNER_ONLINE_SECONDS:
            return {"ok": False, "error": f"Runner '{runner.name}' is offline — start it with `secondme-client runner`"}
        job = await jobs.create("worker_task", f"git {task['op']} → {runner.name}", {
            "git": task, "workdir": task["folder"], "workspace_id": scope.workspace_id}, runner_id=runner_id)
        done = await jobs.wait_for(job.id, 900)
        if done is not None and done.status == JOB_DONE:
            return {"ok": True, **(done.result.get("data") or {})}
        return {"ok": False, "error": (done.error if done else "task lost") or "failed"}

    return dispatch
