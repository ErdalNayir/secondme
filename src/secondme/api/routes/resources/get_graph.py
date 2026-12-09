"""GET /resources/graph - Nodes/edges for the knowledge map."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.knowledge.queries import KnowledgeGraphQuery

router = APIRouter(prefix="/resources", tags=["knowledge"])


@router.get("/graph")
async def get_graph(request: Request):
    """Nodes/edges for the knowledge map."""
    return success_response(message="Knowledge graph", data=await request.app.state.container.mediator.send(KnowledgeGraphQuery()))
