"""POST /skills/{skill_id}/evals/generate - Generate eval cases."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.evals import GenerateEvalCasesCommand

router = APIRouter(prefix="/skills", tags=["skills"])


@router.post("/{skill_id}/evals/generate")
async def generate_eval_cases(skill_id: str, request: Request):
    items = await request.app.state.container.mediator.send(GenerateEvalCasesCommand(skill_id=skill_id))
    return success_response(message="Cases drafted", data={"items": items})
