"""DELETE /skills/evals/cases/{case_id} - Delete eval case."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.evals import DeleteEvalCaseCommand

router = APIRouter(prefix="/skills", tags=["skills"])


@router.delete("/evals/cases/{case_id}")
async def delete_eval_case(case_id: str, request: Request):
    await request.app.state.container.mediator.send(DeleteEvalCaseCommand(case_id=case_id))
    return success_response(message="Case deleted")
