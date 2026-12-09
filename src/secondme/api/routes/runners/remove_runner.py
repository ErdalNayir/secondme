"""DELETE /runners/{runner_id} - Remove runner."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.jobs import job_service

router = APIRouter(prefix="/runners", tags=["jobs"])


@router.delete("/{runner_id}")
async def remove_runner(runner_id: str, request: Request):
    await job_service(request).remove_runner(runner_id, request.state.user.id)
    return success_response(message="Removed")
