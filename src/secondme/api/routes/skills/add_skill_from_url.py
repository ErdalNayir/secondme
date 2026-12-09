"""POST /skills/candidates/from-url - Add skill from url."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.skill_discovery import AddSkillFromUrlCommand
from secondme.application.skills.dto import UrlDTO

router = APIRouter(prefix="/skills", tags=["skills"])


@router.post("/candidates/from-url")
async def add_skill_from_url(payload: UrlDTO, request: Request):
    data = await request.app.state.container.mediator.send(AddSkillFromUrlCommand(url=payload.url))
    return success_response(message="Ready for review", data=data)
