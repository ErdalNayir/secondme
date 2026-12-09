"""Reject-action use case: discard an action an agent prepared."""

from dataclasses import dataclass

from corewishlib.cqrs import Command

from secondme.application.approvals.views import approval_view
from secondme.application.jobs.service import JobService


@dataclass(slots=True)
class RejectActionCommand(Command):
    action_id: str


class RejectActionHandler:
    def __init__(self, jobs: JobService):
        self._jobs = jobs

    async def handle(self, command: RejectActionCommand) -> dict:
        return approval_view(await self._jobs.decide(command.action_id, approve=False))
