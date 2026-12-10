"""POST /location/refresh - read this computer's location now (Windows Location, else the IP address)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.location.commands.refresh_location import RefreshLocationCommand

router = APIRouter(prefix="/location", tags=["location"])


@router.post("/refresh")
async def refresh_location(request: Request):
    data = await request.app.state.container.mediator.send(RefreshLocationCommand())
    return success_response(message="Location refreshed", data=data)
