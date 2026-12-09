"""DELETE /skills/{skill_id} - Delete skill."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.skills.use_cases import DeleteSkillCommand

router = APIRouter(prefix="/skills", tags=["skills"])


@router.delete("/{skill_id}")
async def delete_skill(skill_id: str, request: Request):
    await request.app.state.container.mediator.send(DeleteSkillCommand(skill_id=skill_id))
    return success_response(message="Skill deleted")
