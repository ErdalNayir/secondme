"""POST /integrations/claude-code/skills/import - Import skills."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.integrations.use_cases import ImportClaudeSkillsCommand

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.post("/claude-code/skills/import")
async def import_skills(request: Request):
    return success_response(message="Skills imported", data=await request.app.state.container.mediator.send(ImportClaudeSkillsCommand()))
