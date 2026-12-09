"""PATCH /connections/{connection_id} - Update connection."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import connector_service
from secondme.application.connectors.dto import ConnectionUpdateDTO
from secondme.application.connectors.service import connection_view

router = APIRouter(prefix="/connections", tags=["connections"])


@router.patch("/{connection_id}")
async def update_connection(connection_id: str, payload: ConnectionUpdateDTO, request: Request):
    connection = await connector_service(request).update(connection_id, payload.name, payload.token, payload.config)
    return success_response(message="Updated", data=connection_view(connection))
