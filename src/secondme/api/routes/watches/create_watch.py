"""POST /watches - create an alarm for new mail / work items / issues."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.automation.commands.create_watch import CreateWatchCommand
from secondme.application.automation.dto import WatchDTO

router = APIRouter(prefix="/watches", tags=["watches"])


@router.post("")
async def create_watch(payload: WatchDTO, request: Request):
    data = await request.app.state.container.mediator.send(CreateWatchCommand(**payload.model_dump()))
    return success_response(message="Watch created", data=data)
