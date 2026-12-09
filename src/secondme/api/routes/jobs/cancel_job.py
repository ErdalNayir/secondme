"""POST /jobs/{job_id}/cancel - Cancel job."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.jobs.use_cases import CancelJobCommand

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/{job_id}/cancel")
async def cancel_job(job_id: str, request: Request):
    return success_response(message="Cancelled", data=await request.app.state.container.mediator.send(CancelJobCommand(job_id=job_id)))
