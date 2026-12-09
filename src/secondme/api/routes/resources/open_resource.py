"""POST /resources/{resource_id}/open - Record that the resource was opened (feeds habits and the forgotten list)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.knowledge.commands import OpenResourceCommand

router = APIRouter(prefix="/resources", tags=["knowledge"])


@router.post("/{resource_id}/open")
async def open_resource(resource_id: str, request: Request):
    """Record that the resource was opened (feeds habits and the forgotten list)."""
    data = await request.app.state.container.mediator.send(OpenResourceCommand(resource_id=resource_id))
    return success_response(message="Opened", data=data)
