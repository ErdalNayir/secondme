"""GET /resources/{resource_id} - Get resource."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.knowledge.queries import GetResourceQuery

router = APIRouter(prefix="/resources", tags=["knowledge"])


@router.get("/{resource_id}")
async def get_resource(resource_id: str, request: Request):
    data = await request.app.state.container.mediator.send(GetResourceQuery(resource_id=resource_id))
    return success_response(message="Resource", data=data)
