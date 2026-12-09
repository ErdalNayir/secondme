"""Approve-action use case: run an action an agent prepared (e.g. actually send the email)."""

from dataclasses import dataclass

from corewishlib.cqrs import Command

from secondme.application.approvals.views import approval_view
from secondme.application.jobs.service import JobService


@dataclass(slots=True)
class ApproveActionCommand(Command):
    action_id: str


class ApproveActionHandler:
    def __init__(self, jobs: JobService):
        self._jobs = jobs

    async def handle(self, command: ApproveActionCommand) -> dict:
        return approval_view(await self._jobs.decide(command.action_id, approve=True))
