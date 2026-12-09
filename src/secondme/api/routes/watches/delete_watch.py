"""DELETE /watches/{watch_id} - remove an alarm."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.automation.commands.delete_watch import DeleteWatchCommand

router = APIRouter(prefix="/watches", tags=["watches"])


@router.delete("/{watch_id}")
async def delete_watch(watch_id: str, request: Request):
    data = await request.app.state.container.mediator.send(DeleteWatchCommand(watch_id=watch_id))
    return success_response(message="Watch removed", data=data)
