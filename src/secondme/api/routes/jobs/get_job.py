"""GET /jobs/{job_id} - Get job."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.jobs.use_cases import GetJobQuery

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}")
async def get_job(job_id: str, request: Request, since: int = 0):
    data = await request.app.state.container.mediator.send(GetJobQuery(job_id=job_id, since=max(0, since)))
    return success_response(message="Job", data=data)
