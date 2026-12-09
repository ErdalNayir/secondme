"""POST /connections/microsoft/start - open Microsoft's sign-in page (Outlook, Calendar, OneDrive)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import connector_service, microsoft_redirect_uri
from secondme.application.connectors.dto import MicrosoftStartDTO

router = APIRouter(prefix="/connections", tags=["connections"])


@router.post("/microsoft/start")
async def microsoft_start(payload: MicrosoftStartDTO, request: Request):
    url = await connector_service(request).microsoft_start(payload.name, payload.scope, microsoft_redirect_uri(request))
    return success_response(message="Open the sign-in page", data={"auth_url": url})
