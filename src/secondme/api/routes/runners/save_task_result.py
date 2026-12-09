"""POST /runners/tasks/{job_id}/result - Save task result."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.jobs import job_service
from secondme.application.jobs.dto import ResultDTO
from secondme.application.jobs.use_cases import job_view

router = APIRouter(prefix="/runners", tags=["jobs"])


@router.post("/tasks/{job_id}/result")
async def save_task_result(job_id: str, payload: ResultDTO, request: Request):
    job = await job_service(request).runner_finish(job_id, request.state.user.id, payload.model_dump())
    return success_response(message="Saved", data=job_view(job, include_result=False))
