"""POST /settings/providers/{provider_id}/test - Test provider."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.settings.use_cases import TestProviderCommand

router = APIRouter(prefix="/settings", tags=["settings"])


@router.post("/providers/{provider_id}/test")
async def test_provider(provider_id: str, request: Request):
    data = await request.app.state.container.mediator.send(TestProviderCommand(provider_id=provider_id))
    return success_response(message="Tested", data=data)
