"""GET /system/background - is SecondMe running in the background, and does it start at login."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.background.queries.get_background_status import GetBackgroundStatusQuery

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/background")
async def get_background_status(request: Request):
    data = await request.app.state.container.mediator.send(GetBackgroundStatusQuery())
    return success_response(message="Background status", data=data)
