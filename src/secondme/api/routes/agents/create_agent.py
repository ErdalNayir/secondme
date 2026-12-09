"""POST /agents - Create agent."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.agents.dto import AgentDTO
from secondme.application.agents.use_cases import CreateAgentCommand

router = APIRouter(prefix="/agents", tags=["agents"])


@router.post("")
async def create_agent(payload: AgentDTO, request: Request):
    data = await request.app.state.container.mediator.send(CreateAgentCommand(**payload.model_dump()))
    return success_response(message="Agent created", data=data)
