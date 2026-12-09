"""DELETE /settings/providers/{provider_id} - Delete provider."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.settings.use_cases import DeleteProviderCommand

router = APIRouter(prefix="/settings", tags=["settings"])


@router.delete("/providers/{provider_id}")
async def delete_provider(provider_id: str, request: Request):
    data = await request.app.state.container.mediator.send(DeleteProviderCommand(provider_id=provider_id))
    return success_response(message="Provider removed", data=data)
