"""POST /connections/{connection_id}/test - Test connection."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import connector_service
from secondme.application.connectors.service import connection_view

router = APIRouter(prefix="/connections", tags=["connections"])


@router.post("/{connection_id}/test")
async def test_connection(connection_id: str, request: Request):
    return success_response(message="Tested", data=connection_view(await connector_service(request).test(connection_id)))
