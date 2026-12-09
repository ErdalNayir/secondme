"""POST /memories - Remember."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.memory.dto import MemoryDTO
from secondme.application.memory.use_cases import RememberCommand

router = APIRouter(prefix="/memories", tags=["memory"])


@router.post("")
async def remember(payload: MemoryDTO, request: Request):
    data = await request.app.state.container.mediator.send(RememberCommand(**payload.model_dump()))
    return success_response(message="Remembered" if data["created"] else "Merged with an existing memory", data=data)
