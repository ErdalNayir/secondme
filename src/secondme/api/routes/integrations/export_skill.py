"""POST /integrations/claude-code/skills/{skill_id}/export - Export skill."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.integrations.use_cases import ExportSkillCommand

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.post("/claude-code/skills/{skill_id}/export")
async def export_skill(skill_id: str, request: Request):
    return success_response(message="Exported", data=await request.app.state.container.mediator.send(ExportSkillCommand(skill_id=skill_id)))
