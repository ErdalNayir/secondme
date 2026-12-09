"""POST /teams/{team_id}/run - Run team."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.teams.dto import RunTeamDTO
from secondme.application.teams.use_cases import RunTeamCommand

router = APIRouter(prefix="/teams", tags=["teams"])


@router.post("/{team_id}/run")
async def run_team(team_id: str, payload: RunTeamDTO, request: Request):
    data = await request.app.state.container.mediator.send(RunTeamCommand(team_id=team_id, task=payload.task, workdir=payload.workdir))
    return success_response(message="Team finished", data=data)
