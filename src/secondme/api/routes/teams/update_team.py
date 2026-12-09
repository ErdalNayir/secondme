"""PATCH /teams/{team_id} - Update team."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.teams.dto import TeamUpdateDTO
from secondme.application.teams.use_cases import UpdateTeamCommand

router = APIRouter(prefix="/teams", tags=["teams"])


@router.patch("/{team_id}")
async def update_team(team_id: str, payload: TeamUpdateDTO, request: Request):
    command = UpdateTeamCommand(team_id=team_id, changes=payload.model_dump(exclude_none=True))
    return success_response(message="Team updated", data=await request.app.state.container.mediator.send(command))
