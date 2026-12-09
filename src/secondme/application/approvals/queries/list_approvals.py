"""List-approvals use case: actions waiting for your yes / no."""

from dataclasses import dataclass

from corewishlib.cqrs import Query

from secondme.application.approvals.views import approval_view
from secondme.application.jobs.service import JobService


@dataclass(slots=True)
class ListApprovalsQuery(Query):
    pass


class ListApprovalsHandler:
    def __init__(self, jobs: JobService):
        self._jobs = jobs

    async def handle(self, query: ListApprovalsQuery) -> dict:
        return {"items": [approval_view(j) for j in await self._jobs.waiting()]}
