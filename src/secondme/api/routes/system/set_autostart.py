"""PUT /system/background/autostart - turn start-at-login on or off."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.background.commands.set_autostart import SetAutostartCommand
from secondme.application.background.dto import AutostartDTO

router = APIRouter(prefix="/system", tags=["system"])


@router.put("/background/autostart")
async def set_autostart(payload: AutostartDTO, request: Request):
    data = await request.app.state.container.mediator.send(SetAutostartCommand(**payload.model_dump()))
    return success_response(message="Start at login updated", data=data)
