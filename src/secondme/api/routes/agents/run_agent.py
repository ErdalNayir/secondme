"""POST /agents/{agent_id}/run - Run agent."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.agents.dto import RunAgentDTO
from secondme.application.agents.use_cases import RunAgentCommand

router = APIRouter(prefix="/agents", tags=["agents"])


@router.post("/{agent_id}/run")
async def run_agent(agent_id: str, payload: RunAgentDTO, request: Request):
    command = RunAgentCommand(agent_id=agent_id, prompt=payload.prompt, workdir=payload.workdir)
    data = await request.app.state.container.mediator.send(command)
    return success_response(message="Agent finished", data=data)
