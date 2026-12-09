"""GET /resources/semantic/status - Is meaning-based search configured for this workspace?."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

router = APIRouter(prefix="/resources", tags=["knowledge"])


@router.get("/semantic/status")
async def semantic_status(request: Request):
    """Is meaning-based search configured for this workspace?"""
    from secondme.application.knowledge.semantic_use_cases import SemanticStatusQuery

    return success_response(message="Semantic search", data=await request.app.state.container.mediator.send(SemanticStatusQuery()))
