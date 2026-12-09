"""GET /settings - Get settings."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.settings.use_cases import GetSettingsQuery

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
async def get_settings(request: Request):
    return success_response(message="Settings", data=await request.app.state.container.mediator.send(GetSettingsQuery()))
