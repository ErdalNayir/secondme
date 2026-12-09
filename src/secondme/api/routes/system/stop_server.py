"""POST /system/background/stop - quit the background server."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.background.commands.stop_server import StopServerCommand

router = APIRouter(prefix="/system", tags=["system"])


@router.post("/background/stop")
async def stop_server(request: Request):
    data = await request.app.state.container.mediator.send(StopServerCommand())
    return success_response(message="SecondMe is stopping", data=data)
