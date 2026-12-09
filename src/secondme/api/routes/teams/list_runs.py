"""GET /teams/runs - List runs."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.teams.use_cases import ListTeamRunsQuery

router = APIRouter(prefix="/teams", tags=["teams"])


@router.get("/runs")
async def list_runs(request: Request, team_id: str = "", limit: int = 20):
    data = await request.app.state.container.mediator.send(ListTeamRunsQuery(team_id=team_id, limit=limit))
    return success_response(message="Team runs", data={"items": data})
