"""POST /resources/note - Save a note."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.knowledge.commands import SaveNoteCommand
from secondme.application.knowledge.dto import SaveNoteDTO

router = APIRouter(prefix="/resources", tags=["knowledge"])


@router.post("/note")
async def save_note(payload: SaveNoteDTO, request: Request):
    """Save a note."""
    data = await request.app.state.container.mediator.send(SaveNoteCommand(title=payload.title, text=payload.text, tags=payload.tags))
    return success_response(message="Note saved", data=data)
