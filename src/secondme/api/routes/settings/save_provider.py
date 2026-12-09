"""POST /settings/providers - Add (no id) or update a provider."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.settings.dto import ProviderDTO
from secondme.application.settings.use_cases import SaveProviderCommand

router = APIRouter(prefix="/settings", tags=["settings"])


@router.post("/providers")
async def save_provider(payload: ProviderDTO, request: Request):
    """Add (no id) or update a provider."""
    data = await request.app.state.container.mediator.send(SaveProviderCommand(provider=payload.model_dump()))
    return success_response(message="Provider saved", data=data)
