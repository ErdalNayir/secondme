"""PATCH /memories/{memory_id} - Update memory."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.memory.dto import MemoryUpdateDTO
from secondme.application.memory.use_cases import UpdateMemoryCommand

router = APIRouter(prefix="/memories", tags=["memory"])


@router.patch("/{memory_id}")
async def update_memory(memory_id: str, payload: MemoryUpdateDTO, request: Request):
    command = UpdateMemoryCommand(memory_id=memory_id, changes=payload.model_dump(exclude_none=True))
    return success_response(message="Memory updated", data=await request.app.state.container.mediator.send(command))
