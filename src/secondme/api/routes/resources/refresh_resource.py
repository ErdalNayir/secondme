"""POST /resources/{resource_id}/refresh - Re-fetch and re-enrich with the current AI model."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.knowledge.commands import RefreshResourceCommand

router = APIRouter(prefix="/resources", tags=["knowledge"])


@router.post("/{resource_id}/refresh")
async def refresh_resource(resource_id: str, request: Request):
    """Re-fetch and re-enrich with the current AI model."""
    data = await request.app.state.container.mediator.send(RefreshResourceCommand(resource_id=resource_id))
    return success_response(message="Refreshed", data=data)
