"""POST /resources/url - Save a URL: fetch, summarize, auto-tag."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.knowledge.commands import SaveUrlCommand
from secondme.application.knowledge.dto import SaveUrlDTO

router = APIRouter(prefix="/resources", tags=["knowledge"])


@router.post("/url")
async def save_url(payload: SaveUrlDTO, request: Request):
    """Save a URL: fetch, summarize, auto-tag."""
    result = await request.app.state.container.mediator.send(SaveUrlCommand(url=payload.url, note=payload.note, tags=payload.tags))
    return success_response(message="Saved" if result["created"] else "Already in your brain", data=result)
