"""PATCH /agents/{agent_id} - Update agent."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.agents.dto import AgentUpdateDTO
from secondme.application.agents.use_cases import UpdateAgentCommand

router = APIRouter(prefix="/agents", tags=["agents"])


@router.patch("/{agent_id}")
async def update_agent(agent_id: str, payload: AgentUpdateDTO, request: Request):
    command = UpdateAgentCommand(agent_id=agent_id, changes=payload.model_dump(exclude_none=True))
    return success_response(message="Agent updated", data=await request.app.state.container.mediator.send(command))
