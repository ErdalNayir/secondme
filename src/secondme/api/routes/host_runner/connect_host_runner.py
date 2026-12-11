"""POST /host-runner - sign in to a shared server once; this computer then runs its worker agents in the background."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.host_runner.commands.connect_host_runner import ConnectHostRunnerCommand
from secondme.application.host_runner.dto import ConnectHostRunnerDTO

router = APIRouter(prefix="/host-runner", tags=["host-runner"])


@router.post("")
async def connect_host_runner(payload: ConnectHostRunnerDTO, request: Request):
    data = await request.app.state.container.mediator.send(ConnectHostRunnerCommand(**payload.model_dump()))
    return success_response(message="Connected", data=data)
