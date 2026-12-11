"""DELETE /code/conversations/{conversation_id} - remove a saved VS Code chat from the session history."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.code.commands.delete_conversation import DeleteConversationCommand

router = APIRouter(prefix="/code", tags=["code"])


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str, request: Request):
    data = await request.app.state.container.mediator.send(DeleteConversationCommand(conversation_id=conversation_id))
    return success_response(message="Conversation deleted", data=data)
