"""GET /code/conversations - the person's saved VS Code chats (session history), newest first."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.code.queries.list_conversations import ListConversationsQuery

router = APIRouter(prefix="/code", tags=["code"])


@router.get("/conversations")
async def list_conversations(request: Request):
    data = await request.app.state.container.mediator.send(ListConversationsQuery())
    return success_response(message="Conversations", data=data)
