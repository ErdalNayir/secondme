"""POST /jobs - Start a team / agent / skill run in the background. Poll GET /jobs/{id}?since=n for progress."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.jobs.dto import StartRunDTO
from secondme.application.jobs.use_cases import StartRunCommand

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("")
async def start_run(payload: StartRunDTO, request: Request):
    """Start a team / agent / skill run in the background. Poll GET /jobs/{id}?since=n for progress."""
    data = await request.app.state.container.mediator.send(StartRunCommand(**payload.model_dump()))
    return success_response(message="Started", data=data)
