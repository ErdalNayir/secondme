"""GET /jobs - List jobs."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.jobs.use_cases import ListJobsQuery

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("")
async def list_jobs(request: Request, limit: int = 30):
    items = await request.app.state.container.mediator.send(ListJobsQuery(limit=min(limit, 100)))
    return success_response(message="Jobs", data={"items": items})
