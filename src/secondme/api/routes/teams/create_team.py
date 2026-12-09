"""POST /teams - Create team."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.teams.dto import TeamDTO
from secondme.application.teams.use_cases import CreateTeamCommand

router = APIRouter(prefix="/teams", tags=["teams"])


@router.post("")
async def create_team(payload: TeamDTO, request: Request):
    data = await request.app.state.container.mediator.send(CreateTeamCommand(**payload.model_dump()))
    return success_response(message="Team created", data=data)
