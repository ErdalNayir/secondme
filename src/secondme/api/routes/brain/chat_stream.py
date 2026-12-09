"""POST /brain/chat/stream - talk to the brain and watch it work: live steps (web search, tools, checks), then the answer."""

import asyncio
import json

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from corewishlib.exceptions import CommonException

from secondme.application.brain.commands import ChatCommand
from secondme.application.brain.dto import ChatDTO
from secondme.application.common import progress

router = APIRouter(prefix="/brain", tags=["brain"])


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"


@router.post("/chat/stream")
async def chat_stream(payload: ChatDTO, request: Request):
    """Server-sent events: {"type": "progress", "kind", "message", ...} while working, then {"type": "done", "data"}."""
    queue: asyncio.Queue = asyncio.Queue()

    def sink(event: dict) -> None:
        if event.get("kind") != "heartbeat":
            queue.put_nowait({"type": "progress", **event})

    command = ChatCommand(message=payload.message, conversation_id=payload.conversation_id, web=payload.web)
    token = progress.set_sink(sink)
    try:  # the task copies this context: the scope and the progress sink
        task = asyncio.create_task(request.app.state.container.mediator.send(command))
    finally:
        progress.reset_sink(token)

    async def events():
        while True:
            getter = asyncio.ensure_future(queue.get())
            done, _ = await asyncio.wait({task, getter}, return_when=asyncio.FIRST_COMPLETED)
            if getter in done:
                yield _sse(getter.result())
                continue
            getter.cancel()
            while not queue.empty():
                yield _sse(queue.get_nowait())
            try:
                yield _sse({"type": "done", "data": task.result()})
            except CommonException as exc:
                yield _sse({"type": "error", "status": exc.status_code, "message": str(exc.detail)})
            except Exception as exc:  # pragma: no cover - logged by the mediator
                yield _sse({"type": "error", "status": 500, "message": f"{type(exc).__name__}: {str(exc)[:300]}"})
            return

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
