"""POST /skills/{skill_id}/evals/run - Background job: every case on every chosen model, graded. Poll /jobs/{id}."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.evals import RunEvalCommand
from secondme.application.skills.dto import EvalRunDTO

router = APIRouter(prefix="/skills", tags=["skills"])


@router.post("/{skill_id}/evals/run")
async def run_eval(skill_id: str, payload: EvalRunDTO, request: Request):
    """Background job: every case on every chosen model, graded. Poll /jobs/{id}."""
    command = RunEvalCommand(skill_id=skill_id, provider_ids=payload.provider_ids)
    return success_response(message="Eval started", data=await request.app.state.container.mediator.send(command))
