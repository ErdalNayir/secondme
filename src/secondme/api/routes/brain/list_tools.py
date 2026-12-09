"""GET /brain/tools - Every tool skills/agents can be given."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.brain.commands import ListToolsQuery

router = APIRouter(prefix="/brain", tags=["brain"])


@router.get("/tools")
async def list_tools(request: Request):
    """Every tool skills/agents can be given."""
    return success_response(message="Tools", data={"items": await request.app.state.container.mediator.send(ListToolsQuery())})
