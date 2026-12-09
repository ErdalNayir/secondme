"""POST /connections/google/start - Google start."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import connector_service, google_redirect_uri
from secondme.application.connectors.dto import GoogleStartDTO

router = APIRouter(prefix="/connections", tags=["connections"])


@router.post("/google/start")
async def google_start(payload: GoogleStartDTO, request: Request):
    url = await connector_service(request).google_start(payload.name, payload.scope, payload.client_id, payload.client_secret,
                                           google_redirect_uri(request))
    return success_response(message="Open the sign-in page", data={"auth_url": url})
