"""GET /runners/{runner_id}/next - Long-poll: returns the next worker task for this runner (only tasks its owner started), or null."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.jobs import job_service

router = APIRouter(prefix="/runners", tags=["jobs"])


@router.get("/{runner_id}/next")
async def get_next_task(runner_id: str, request: Request, wait: float = 20):
    """Long-poll: returns the next worker task for this runner (only tasks its owner started), or null."""
    job = await job_service(request).runner_next(runner_id, request.state.user.id, wait=max(0.0, min(wait, 25.0)))
    return success_response(message="Task" if job else "Idle", data=(
        {"id": job.id, "title": job.title, **job.payload} if job else None))
