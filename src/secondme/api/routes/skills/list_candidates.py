"""GET /skills/candidates/list - List candidates."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.skill_discovery import ListCandidatesQuery

router = APIRouter(prefix="/skills", tags=["skills"])


@router.get("/candidates/list")
async def list_candidates(request: Request, status: str = "pending"):
    items = await request.app.state.container.mediator.send(ListCandidatesQuery(status=status))
    return success_response(message="Candidates", data={"items": items})
