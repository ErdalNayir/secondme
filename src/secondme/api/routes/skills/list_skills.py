"""GET /skills - List skills."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.skills.use_cases import ListSkillsQuery

router = APIRouter(prefix="/skills", tags=["skills"])


@router.get("")
async def list_skills(request: Request):
    return success_response(message="Skills", data={"items": await request.app.state.container.mediator.send(ListSkillsQuery())})
