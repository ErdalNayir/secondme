"""POST /skills/candidates/discover - Search GitHub for skills; results wait for review (nothing is installed)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.skill_discovery import DiscoverSkillsCommand
from secondme.application.skills.dto import DiscoverDTO

router = APIRouter(prefix="/skills", tags=["skills"])


@router.post("/candidates/discover")
async def discover_skills(payload: DiscoverDTO, request: Request):
    """Search GitHub for skills; results wait for review (nothing is installed)."""
    items = await request.app.state.container.mediator.send(DiscoverSkillsCommand(query=payload.query))
    return success_response(message="Found", data={"items": items})
