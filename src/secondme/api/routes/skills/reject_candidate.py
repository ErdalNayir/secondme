"""POST /skills/candidates/{candidate_id}/reject - Reject candidate."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.skill_discovery import RejectCandidateCommand

router = APIRouter(prefix="/skills", tags=["skills"])


@router.post("/candidates/{candidate_id}/reject")
async def reject_candidate(candidate_id: str, request: Request):
    await request.app.state.container.mediator.send(RejectCandidateCommand(candidate_id=candidate_id))
    return success_response(message="Rejected")
