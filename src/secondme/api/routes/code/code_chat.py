"""POST /code/chat - the VS Code extension's coding chat, as server-sent events: live steps, editor tool calls, then the answer."""

import asyncio
import json

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from corewishlib.exceptions import CommonException

from secondme.application.code.commands.code_chat import CodeChatCommand
from secondme.application.code.dto import CodeChatDTO
from secondme.application.common import progress

router = APIRouter(prefix="/code", tags=["code"])


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"


@router.post("/chat")
async def code_chat(payload: CodeChatDTO, request: Request):
    """Events: {"type": "progress", "kind": "token" | "editor_tool" | ...}, then {"type": "done", "data"} or "error".
    For "editor_tool" the extension runs the tool and posts the result to /code/tool-results/{id}."""
    queue: asyncio.Queue = asyncio.Queue()

    def sink(event: dict) -> None:
        if event.get("kind") != "heartbeat":
            queue.put_nowait({"type": "progress", **event})

    token = progress.set_sink(sink)
    try:  # the task copies this context: the scope and the progress sink
        task = asyncio.create_task(request.app.state.container.mediator.send(CodeChatCommand(**payload.model_dump())))
    finally:
        progress.reset_sink(token)

    async def events():
        try:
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
        finally:
            if not task.done():  # the editor closed the stream (Stop button): stop working
                task.cancel()

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
