"""POST /location - the window reports the device's position (navigator.geolocation)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.location.commands.report_location import ReportLocationCommand
from secondme.application.location.dto import ReportLocationDTO

router = APIRouter(prefix="/location", tags=["location"])


@router.post("")
async def report_location(payload: ReportLocationDTO, request: Request):
    data = await request.app.state.container.mediator.send(ReportLocationCommand(**payload.model_dump()))
    return success_response(message="Location updated", data=data)
