"""GET /code/conversations/{conversation_id} - a saved VS Code chat as the extension shows it, to continue it."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.code.queries.get_conversation import GetConversationQuery

router = APIRouter(prefix="/code", tags=["code"])


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str, request: Request):
    data = await request.app.state.container.mediator.send(GetConversationQuery(conversation_id=conversation_id))
    return success_response(message="Conversation", data=data)
