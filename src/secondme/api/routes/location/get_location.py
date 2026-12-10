"""GET /location - the newest known location of the signed-in user."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.location.queries.get_location import GetLocationQuery

router = APIRouter(prefix="/location", tags=["location"])


@router.get("")
async def get_location(request: Request):
    data = await request.app.state.container.mediator.send(GetLocationQuery())
    return success_response(message="Location", data=data)
