"""PATCH /skills/{skill_id} - Update skill."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.skills.dto import SkillUpdateDTO
from secondme.application.skills.use_cases import UpdateSkillCommand

router = APIRouter(prefix="/skills", tags=["skills"])


@router.patch("/{skill_id}")
async def update_skill(skill_id: str, payload: SkillUpdateDTO, request: Request):
    command = UpdateSkillCommand(skill_id=skill_id, changes=payload.model_dump(exclude_none=True))
    return success_response(message="Skill updated", data=await request.app.state.container.mediator.send(command))
