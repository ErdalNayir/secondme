"""PATCH /watches/{watch_id} - pause or resume an alarm."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.automation.commands.set_watch_active import SetWatchActiveCommand
from secondme.application.automation.dto import WatchStateDTO

router = APIRouter(prefix="/watches", tags=["watches"])


@router.patch("/{watch_id}")
async def set_watch_active(watch_id: str, payload: WatchStateDTO, request: Request):
    data = await request.app.state.container.mediator.send(SetWatchActiveCommand(watch_id=watch_id, active=payload.active))
    return success_response(message="Watch updated", data=data)
