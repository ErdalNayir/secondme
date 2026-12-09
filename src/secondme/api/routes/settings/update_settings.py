"""PUT /settings - Update settings."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.settings.dto import SettingsDTO
from secondme.application.settings.use_cases import UpdateSettingsCommand

router = APIRouter(prefix="/settings", tags=["settings"])


@router.put("")
async def update_settings(payload: SettingsDTO, request: Request):
    data = await request.app.state.container.mediator.send(UpdateSettingsCommand(changes=payload.model_dump(exclude_none=True)))
    return success_response(message="Settings saved", data=data)
