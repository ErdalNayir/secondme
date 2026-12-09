"""POST /runners/register - Register runner."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.jobs import job_service
from secondme.application.common.views import to_view
from secondme.application.jobs.dto import RunnerDTO

router = APIRouter(prefix="/runners", tags=["jobs"])


@router.post("/register")
async def register_runner(payload: RunnerDTO, request: Request):
    runner = await job_service(request).register_runner(request.state.user.id, payload.name, payload.platform)
    return success_response(message="Registered", data=to_view(runner))
