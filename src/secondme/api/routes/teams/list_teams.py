"""GET /teams - List teams."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.teams.use_cases import ListTeamsQuery

router = APIRouter(prefix="/teams", tags=["teams"])


@router.get("")
async def list_teams(request: Request):
    return success_response(message="Teams", data={"items": await request.app.state.container.mediator.send(ListTeamsQuery())})
