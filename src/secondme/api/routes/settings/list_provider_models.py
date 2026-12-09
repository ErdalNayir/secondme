"""GET /settings/providers/{provider_id}/models - the models a provider serves (chat and embedding)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.settings.queries.list_provider_models import ListProviderModelsQuery

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("/providers/{provider_id}/models")
async def list_provider_models(provider_id: str, request: Request):
    data = await request.app.state.container.mediator.send(ListProviderModelsQuery(provider_id=provider_id))
    return success_response(message="Models", data=data)
