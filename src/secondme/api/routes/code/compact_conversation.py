"""POST /code/conversations/{conversation_id}/compact - replace a long coding chat with a summary to free context."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.code.commands.compact_conversation import CompactConversationCommand

router = APIRouter(prefix="/code", tags=["code"])


@router.post("/conversations/{conversation_id}/compact")
async def compact_conversation(conversation_id: str, request: Request):
    """The VS Code extension's /compact."""
    data = await request.app.state.container.mediator.send(CompactConversationCommand(conversation_id=conversation_id))
    return success_response(message="Conversation compacted", data=data)
