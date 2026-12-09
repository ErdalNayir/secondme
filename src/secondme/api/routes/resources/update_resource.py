"""PATCH /resources/{resource_id} - Update resource."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.knowledge.commands import UpdateResourceCommand
from secondme.application.knowledge.dto import UpdateResourceDTO

router = APIRouter(prefix="/resources", tags=["knowledge"])


@router.patch("/{resource_id}")
async def update_resource(resource_id: str, payload: UpdateResourceDTO, request: Request):
    changes = payload.model_dump(exclude_none=True)
    data = await request.app.state.container.mediator.send(UpdateResourceCommand(resource_id=resource_id, changes=changes))
    return success_response(message="Resource updated", data=data)
