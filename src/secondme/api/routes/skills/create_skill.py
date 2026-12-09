"""POST /skills - Create skill."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.skills.dto import SkillDTO
from secondme.application.skills.use_cases import CreateSkillCommand

router = APIRouter(prefix="/skills", tags=["skills"])


@router.post("")
async def create_skill(payload: SkillDTO, request: Request):
    data = await request.app.state.container.mediator.send(CreateSkillCommand(**payload.model_dump()))
    return success_response(message="Skill created", data=data)
