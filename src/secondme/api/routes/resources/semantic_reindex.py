"""POST /resources/semantic/reindex - Embed every link, note and memory (background job)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

router = APIRouter(prefix="/resources", tags=["knowledge"])


@router.post("/semantic/reindex")
async def semantic_reindex(request: Request):
    """Embed every link, note and memory (background job)."""
    from secondme.application.knowledge.semantic_use_cases import StartReindexCommand

    return success_response(message="Re-indexing", data=await request.app.state.container.mediator.send(StartReindexCommand()))
