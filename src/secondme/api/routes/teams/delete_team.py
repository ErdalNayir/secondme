"""DELETE /teams/{team_id} - Delete team."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.teams.use_cases import DeleteTeamCommand

router = APIRouter(prefix="/teams", tags=["teams"])


@router.delete("/{team_id}")
async def delete_team(team_id: str, request: Request):
    await request.app.state.container.mediator.send(DeleteTeamCommand(team_id=team_id))
    return success_response(message="Team deleted")
