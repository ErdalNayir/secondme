"""DELETE /resources/{resource_id} - Delete resource."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.knowledge.commands import DeleteResourceCommand

router = APIRouter(prefix="/resources", tags=["knowledge"])


@router.delete("/{resource_id}")
async def delete_resource(resource_id: str, request: Request):
    await request.app.state.container.mediator.send(DeleteResourceCommand(resource_id=resource_id))
    return success_response(message="Resource deleted")
