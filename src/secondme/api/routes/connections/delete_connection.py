"""DELETE /connections/{connection_id} - Delete connection."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import connector_service

router = APIRouter(prefix="/connections", tags=["connections"])


@router.delete("/{connection_id}")
async def delete_connection(connection_id: str, request: Request):
    await connector_service(request).delete(connection_id)
    return success_response(message="Removed")
