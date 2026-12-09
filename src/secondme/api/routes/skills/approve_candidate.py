"""POST /skills/candidates/{candidate_id}/approve - Approve candidate."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.skill_discovery import ApproveCandidateCommand
from secondme.application.skills.dto import ApproveDTO

router = APIRouter(prefix="/skills", tags=["skills"])


@router.post("/candidates/{candidate_id}/approve")
async def approve_candidate(candidate_id: str, payload: ApproveDTO, request: Request):
    command = ApproveCandidateCommand(candidate_id=candidate_id, name=payload.name)
    return success_response(message="Installed", data=await request.app.state.container.mediator.send(command))
