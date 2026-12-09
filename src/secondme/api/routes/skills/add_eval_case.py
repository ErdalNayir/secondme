"""POST /skills/{skill_id}/evals/cases - Add eval case."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.evals import AddEvalCaseCommand
from secondme.application.skills.dto import EvalCaseDTO

router = APIRouter(prefix="/skills", tags=["skills"])


@router.post("/{skill_id}/evals/cases")
async def add_eval_case(skill_id: str, payload: EvalCaseDTO, request: Request):
    command = AddEvalCaseCommand(skill_id=skill_id, **payload.model_dump())
    return success_response(message="Case added", data=await request.app.state.container.mediator.send(command))
