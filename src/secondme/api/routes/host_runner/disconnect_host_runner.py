"""DELETE /host-runner - stop running the shared server's worker agents on this computer and forget the sign-in."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.host_runner.commands.disconnect_host_runner import DisconnectHostRunnerCommand

router = APIRouter(prefix="/host-runner", tags=["host-runner"])


@router.delete("")
async def disconnect_host_runner(request: Request):
    data = await request.app.state.container.mediator.send(DisconnectHostRunnerCommand())
    return success_response(message="Disconnected", data=data)
