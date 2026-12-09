"""POST /brain/chat - Talk to the brain. It searches your knowledge, saves URLs you send, runs skills and teams."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.brain.commands import ChatCommand
from secondme.application.brain.dto import ChatDTO

router = APIRouter(prefix="/brain", tags=["brain"])


@router.post("/chat")
async def chat(payload: ChatDTO, request: Request):
    """Talk to the brain. It searches your knowledge, saves URLs you send, runs skills and teams."""
    command = ChatCommand(message=payload.message, conversation_id=payload.conversation_id, web=payload.web)
    return success_response(message="Answer", data=await request.app.state.container.mediator.send(command))
