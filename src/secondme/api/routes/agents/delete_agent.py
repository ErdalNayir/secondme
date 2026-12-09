"""DELETE /agents/{agent_id} - Delete agent."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.agents.use_cases import DeleteAgentCommand

router = APIRouter(prefix="/agents", tags=["agents"])


@router.delete("/{agent_id}")
async def delete_agent(agent_id: str, request: Request):
    await request.app.state.container.mediator.send(DeleteAgentCommand(agent_id=agent_id))
    return success_response(message="Agent deleted")
