"""GET /host-runner - is this computer running a shared server's worker agents (server, state, error)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.host_runner.queries.get_host_runner import GetHostRunnerQuery

router = APIRouter(prefix="/host-runner", tags=["host-runner"])


@router.get("")
async def get_host_runner(request: Request):
    data = await request.app.state.container.mediator.send(GetHostRunnerQuery())
    return success_response(message="Host runner", data=data)
