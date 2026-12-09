"""POST /runners/tasks/{job_id}/git-auth - Just-in-time credential for a git task running on the caller's own runner."""

from fastapi import APIRouter, Request

from corewishlib.exceptions import BusinessException
from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import connector_service
from secondme.application.connectors.dto import GitAuthDTO

router = APIRouter(prefix="/runners", tags=["connections"])


@router.post("/tasks/{job_id}/git-auth")
async def get_git_credential(job_id: str, payload: GitAuthDTO, request: Request):
    """Just-in-time credential for a git task running on the caller's own runner."""
    job = await request.app.state.container.jobs.runner_task(job_id, request.state.user.id)
    if not job.payload.get("git"):
        raise BusinessException("Not a git task")
    if job.payload["git"]["op"] == "clone" and payload.url != job.payload["git"].get("url"):
        raise BusinessException("URL does not match the task")
    return success_response(message="Credential", data=await connector_service(request).runner_git_auth(payload.url))
