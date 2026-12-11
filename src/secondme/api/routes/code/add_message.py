"""POST /code/conversations/{conversation_id}/messages - a message sent while the chat works: it joins the running task."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.code.commands.add_message import AddMessageCommand
from secondme.application.code.dto import AddMessageDTO

router = APIRouter(prefix="/code", tags=["code"])


@router.post("/conversations/{conversation_id}/messages")
async def add_message(conversation_id: str, payload: AddMessageDTO, request: Request):
    """409 when the chat isn't working: then the extension sends it as a normal message."""
    data = await request.app.state.container.mediator.send(AddMessageCommand(conversation_id=conversation_id,
                                                                             **payload.model_dump()))
    return success_response(message="Added to the running task", data=data)
