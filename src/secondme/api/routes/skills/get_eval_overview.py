"""GET /skills/{skill_id}/evals - Get eval overview."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.evals import EvalOverviewQuery

router = APIRouter(prefix="/skills", tags=["skills"])


@router.get("/{skill_id}/evals")
async def get_eval_overview(skill_id: str, request: Request):
    return success_response(message="Evals", data=await request.app.state.container.mediator.send(
        EvalOverviewQuery(skill_id=skill_id)))
