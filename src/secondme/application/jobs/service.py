"""JobService — background work with live progress, and the runner protocol.

  create()        stores a job and queues it (server jobs) or leaves it for a runner (runner_id set)
  execute()       runs one job in the request scope of its creator; every emit() lands in job.events
  run_loop()      consumer loop (N per process; with Redis, any replica can take a job)
  runner_next()   a user's runner long-polls for ITS OWN tasks only
  runner_finish() the runner reports the result; the waiting team run continues

Security: a runner only ever receives tasks created by its owner, so a teammate in a shared
workspace can never make code run on your computer.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from uuid import uuid4

from loguru import logger

from corewishlib.exceptions import AuthorizationException, BusinessException, NotFoundException
from corewishlib.utils import utc_now_naive

from secondme.application.common import progress
from secondme.application.common.interfaces import IJobQueue
from secondme.application.common.scope import Scope, current_scope, use_scope
from secondme.domain.entities import Job, Runner
from secondme.domain.entities.work import (
    JOB_CANCELLED,
    JOB_DONE,
    JOB_FAILED,
    JOB_FINAL,
    JOB_QUEUED,
    JOB_RUNNING,
    JOB_WAITING,
)
from secondme.domain.repositories import JobRepository, MembershipRepository, RunnerRepository

Handler = Callable[[Job], Awaitable[dict]]
MAX_EVENTS = 500


class JobService:
    def __init__(self, jobs: JobRepository, runners: RunnerRepository, memberships: MembershipRepository, queue: IJobQueue):
        self._jobs = jobs
        self._runners = runners
        self._memberships = memberships
        self._queue = queue
        self._handlers: dict[str, Handler] = {}
        self.notifier = None  # Notifier (set by the container): "your run finished / failed"

    def register(self, kind: str, handler: Handler) -> None:
        self._handlers[kind] = handler

    # -- jobs -------------------------------------------------------------------

    async def create(self, kind: str, title: str, payload: dict, runner_id: str = "", parent_id: str = "",
                     hold: bool = False) -> Job:
        """hold=True: the job waits for its creator's approval (approve() queues it, reject() cancels it)."""
        if runner_id:
            await self.own_runner(runner_id, current_scope().user_id)
        elif kind not in self._handlers:
            raise BusinessException(f"Unknown job kind: {kind}")
        job = Job(id=str(uuid4()), kind=kind, title=title[:300], payload=payload, runner_id=runner_id, parent_id=parent_id)
        if hold:
            job.status = JOB_WAITING
        await self._jobs.add(job)
        if not runner_id and not hold:
            await self._queue.push(job.id)
        return job

    async def waiting(self) -> list[Job]:
        """Actions waiting for the current person's approval in this workspace."""
        user_id = current_scope().user_id
        return [j for j in await self._jobs.list_all() if j.status == JOB_WAITING and j.created_by == user_id]

    async def decide(self, job_id: str, approve: bool) -> Job:
        job = await self.get(job_id)
        if job.created_by != current_scope().user_id:
            raise AuthorizationException("Only the person it was prepared for can approve it")
        if job.status != JOB_WAITING:
            raise BusinessException("This action was already approved, rejected or expired")
        if approve:
            job.status = JOB_QUEUED
            await self._jobs.save_unscoped(job)
            await self._queue.push(job.id)
        else:
            job.status, job.finished_at = JOB_CANCELLED, utc_now_naive()
            await self._jobs.save_unscoped(job)
        return job

    async def get(self, job_id: str) -> Job:
        job = await self._jobs.get_by_id(job_id)  # scoped: only jobs of the current workspace
        if job is None:
            raise NotFoundException("Job not found")
        return job

    async def list(self, limit: int = 30) -> list[Job]:
        return (await self._jobs.list_all())[:limit]

    async def cancel(self, job_id: str) -> Job:
        job = await self.get(job_id)
        if job.status not in JOB_FINAL:
            job.status, job.finished_at = JOB_CANCELLED, utc_now_naive()
            await self._jobs.save_unscoped(job)
        return job

    async def wait_for(self, job_id: str, timeout: float) -> Job:
        """Poll until a (child) job finishes — used by a team run waiting for its runner task."""
        deadline = time.monotonic() + timeout
        while True:
            job = await self._jobs.get_unscoped(job_id)
            if job is None or job.status in JOB_FINAL:
                return job
            if time.monotonic() > deadline:
                job.status, job.error, job.finished_at = JOB_FAILED, f"No result within {int(timeout)}s", utc_now_naive()
                await self._jobs.save_unscoped(job)
                return job
            progress.emit("heartbeat")  # lets a cancelled parent stop waiting
            await asyncio.sleep(1.0)

    # -- execution ------------------------------------------------------------------

    async def run_loop(self) -> None:
        while True:
            try:
                job_id = await self._queue.pop(timeout=5)
                if job_id:
                    await self.execute(job_id)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # never let the consumer die
                logger.exception(f"Job loop error: {exc}")
                await asyncio.sleep(1)

    async def execute(self, job_id: str) -> None:
        job = await self._jobs.get_unscoped(job_id)
        if job is None or job.status != JOB_QUEUED:
            return
        membership = await self._memberships.get(job.workspace_id, job.created_by)
        if membership is None:  # creator left the workspace in the meantime
            job.status, job.error = JOB_FAILED, "Creator is no longer a member of this workspace"
            await self._jobs.save_unscoped(job)
            return
        job.status, job.started_at = JOB_RUNNING, utc_now_naive()
        await self._jobs.save_unscoped(job)
        scope = Scope(user_id=job.created_by, workspace_id=job.workspace_id, role=membership.role)

        def sink(event: dict) -> None:
            if event["kind"] == "heartbeat":
                if self._is_cancelled(job.id):
                    raise progress.Cancelled()
                return
            event["at"] = utc_now_naive().isoformat() + "Z"
            job.events = (job.events + [event])[-MAX_EVENTS:]
            if self._is_cancelled(job.id):
                raise progress.Cancelled()
            self._save_sync(job)

        token = progress.set_sink(sink)
        try:
            with use_scope(scope):
                result = await self._handlers[job.kind](job)
            job.status, job.result = JOB_DONE, result or {}
        except progress.Cancelled:
            job.status = JOB_CANCELLED
        except Exception as exc:
            logger.exception(f"Job {job.id} ({job.kind}) failed")
            job.status, job.error = JOB_FAILED, f"{type(exc).__name__}: {str(exc)[:500]}"
        finally:
            progress.reset_sink(token)
        job.finished_at = utc_now_naive()
        await self._jobs.save_unscoped(job)
        await self._notify_finished(job)

    async def _notify_finished(self, job: Job) -> None:
        link = JOB_LINKS.get(job.kind)
        if self.notifier is None or link is None or job.status not in (JOB_DONE, JOB_FAILED):
            return
        target = job.payload.get("target_id") or job.payload.get("skill_id") or ""
        route = f"{link}?id={target}" if target and link != "#/settings" else link
        if job.status == JOB_DONE:
            await self.notifier.notify(job.created_by, "success", f"Finished: {job.title}", "", route, job.workspace_id)
        else:
            await self.notifier.notify(job.created_by, "error", f"Failed: {job.title}", job.error, route, job.workspace_id)

    def _is_cancelled(self, job_id: str) -> bool:
        return self._jobs.status_now(job_id) == JOB_CANCELLED

    def _save_sync(self, job: Job) -> None:
        self._jobs.save_events_now(job.id, job.events)

    async def fail_interrupted(self) -> None:
        count = await self._jobs.fail_interrupted()
        if count:
            logger.warning(f"{count} job(s) interrupted by the last shutdown were marked failed")

    # -- runners ---------------------------------------------------------------------

    async def register_runner(self, user_id: str, name: str, platform: str) -> Runner:
        for runner in await self._runners.for_user(user_id):
            if runner.name == name:  # re-registering the same machine reuses its id
                runner.platform, runner.last_seen_at = platform, utc_now_naive()
                return await self._runners.update(runner)
        runner = Runner(id=str(uuid4()), user_id=user_id, name=name[:120], platform=platform[:120],
                        last_seen_at=utc_now_naive())
        return await self._runners.add(runner)

    async def my_runners(self, user_id: str) -> list[Runner]:
        return await self._runners.for_user(user_id)

    async def own_runner(self, runner_id: str, user_id: str) -> Runner:
        runner = await self._runners.get_by_id(runner_id)
        if runner is None or runner.user_id != user_id:
            raise AuthorizationException("That runner isn't yours — pick one of your own computers")
        return runner

    async def remove_runner(self, runner_id: str, user_id: str) -> None:
        await self.own_runner(runner_id, user_id)
        await self._runners.delete(runner_id)

    async def runner_next(self, runner_id: str, user_id: str, wait: float = 20) -> Job | None:
        runner = await self.own_runner(runner_id, user_id)
        deadline = time.monotonic() + wait
        while True:
            runner.last_seen_at = utc_now_naive()
            await self._runners.update(runner)
            job = await self._jobs.next_for_runner(runner_id)
            if job is not None:
                if job.created_by != user_id:  # defence in depth: never run someone else's task
                    job.status, job.error = JOB_FAILED, "Runner owner mismatch"
                    await self._jobs.save_unscoped(job)
                    continue
                job.started_at = utc_now_naive()
                await self._jobs.save_unscoped(job)
                return job
            if time.monotonic() > deadline:
                return None
            await asyncio.sleep(1.0)

    async def runner_task(self, job_id: str, user_id: str) -> Job:
        """A task currently assigned to one of this user's runners (for just-in-time credentials)."""
        job = await self._jobs.get_unscoped(job_id)
        if job is None or not job.runner_id or job.status in JOB_FINAL or job.started_at is None:
            raise NotFoundException("Task not found or not running")
        await self.own_runner(job.runner_id, user_id)
        if job.created_by != user_id:
            raise AuthorizationException("Runner owner mismatch")
        return job

    async def runner_finish(self, job_id: str, user_id: str, result: dict) -> Job:
        job = await self._jobs.get_unscoped(job_id)
        if job is None or not job.runner_id:
            raise NotFoundException("Task not found")
        await self.own_runner(job.runner_id, user_id)
        if job.status in JOB_FINAL:
            return job
        job.result = result
        job.status = JOB_DONE if result.get("ok", True) else JOB_FAILED
        job.error = "" if job.status == JOB_DONE else str(result.get("output", ""))[:500]
        job.finished_at = utc_now_naive()
        return await self._jobs.save_unscoped(job)


# Background jobs that tell their creator when they end (and where to look).
JOB_LINKS = {"team_run": "#/teams", "agent_run": "#/agents", "skill_run": "#/skills", "skill_eval": "#/skills",
             "reindex": "#/settings", "gmail_send": "#/brain", "calendar_create": "#/brain", "gmail_reply": "#/brain",
             "outlook_send": "#/brain", "outlook_reply": "#/brain", "outlook_event": "#/brain", "create_tool": "#/tools"}
