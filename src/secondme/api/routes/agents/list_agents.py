"""GET /agents - List agents."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.agents.use_cases import ListAgentsQuery

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("")
async def list_agents(request: Request):
    return success_response(message="Agents", data={"items": await request.app.state.container.mediator.send(ListAgentsQuery())})
