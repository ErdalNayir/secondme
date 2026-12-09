"""GET /connections - List connections."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import connector_service, google_redirect_uri
from secondme.application.connectors.service import connection_view

router = APIRouter(prefix="/connections", tags=["connections"])


@router.get("")
async def list_connections(request: Request, kind: str = ""):
    items = await connector_service(request).visible(kind or None)
    return success_response(message="Connections", data={"items": [connection_view(c) for c in items],
                                                         "google_redirect_uri": google_redirect_uri(request)})
