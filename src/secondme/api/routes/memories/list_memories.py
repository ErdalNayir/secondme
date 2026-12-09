"""GET /memories - list memories, optionally paged (project omitted = all, "" = global only)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.memory.use_cases import ListMemoriesQuery

router = APIRouter(prefix="/memories", tags=["memory"])


@router.get("")
async def list_memories(request: Request, project: str | None = None, kind: str = "", q: str = "", page: int = 0,
                        page_size: int = 20):
    """project omitted = all; project="" (empty) = global memories only; page=0 = everything."""
    query = ListMemoriesQuery(project=project, kind=kind, q=q, page=page, page_size=page_size)
    data = await request.app.state.container.mediator.send(query)
    return success_response(message="Memories", data=data)
