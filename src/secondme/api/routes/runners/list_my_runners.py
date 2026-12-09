"""GET /runners - List my runners."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.jobs import job_service
from secondme.application.common.views import to_view

router = APIRouter(prefix="/runners", tags=["jobs"])


@router.get("")
async def list_my_runners(request: Request):
    runners = await job_service(request).my_runners(request.state.user.id)
    return success_response(message="Runners", data={"items": [to_view(r) for r in runners]})
