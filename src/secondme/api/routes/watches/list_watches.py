"""GET /watches - your alarms ("tell me when ...")."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.automation.queries.list_watches import ListWatchesQuery

router = APIRouter(prefix="/watches", tags=["watches"])


@router.get("")
async def list_watches(request: Request):
    data = await request.app.state.container.mediator.send(ListWatchesQuery())
    return success_response(message="Watches", data=data)
