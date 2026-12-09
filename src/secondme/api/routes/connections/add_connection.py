"""POST /connections - Add connection."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import connector_service
from secondme.application.connectors.dto import ConnectionDTO
from secondme.application.connectors.service import connection_view

router = APIRouter(prefix="/connections", tags=["connections"])


@router.post("")
async def add_connection(payload: ConnectionDTO, request: Request):
    connection = await connector_service(request).create(payload.kind, payload.name, payload.scope, payload.config, payload.token)
    return success_response(message="Connected" if connection.status == "active" else "Saved, but the test failed",
                            data=connection_view(connection))
