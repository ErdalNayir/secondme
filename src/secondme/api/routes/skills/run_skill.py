"""POST /skills/{skill_id}/run - Run skill."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.skills.dto import RunSkillDTO
from secondme.application.skills.use_cases import RunSkillCommand

router = APIRouter(prefix="/skills", tags=["skills"])


@router.post("/{skill_id}/run")
async def run_skill(skill_id: str, payload: RunSkillDTO, request: Request):
    data = await request.app.state.container.mediator.send(RunSkillCommand(skill_id=skill_id, input=payload.input))
    return success_response(message="Skill finished", data=data)
