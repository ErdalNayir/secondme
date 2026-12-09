"""DELETE /memories/{memory_id} - Forget."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.memory.use_cases import ForgetCommand

router = APIRouter(prefix="/memories", tags=["memory"])


@router.delete("/{memory_id}")
async def forget(memory_id: str, request: Request):
    await request.app.state.container.mediator.send(ForgetCommand(memory_id=memory_id))
    return success_response(message="Forgotten")
