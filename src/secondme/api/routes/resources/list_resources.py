"""GET /resources - List or search saved resources (q = keywords, tag = filter)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.knowledge.queries import ListResourcesQuery

router = APIRouter(prefix="/resources", tags=["knowledge"])


@router.get("")
async def list_resources(request: Request, q: str = "", tag: str = "", limit: int = 200, page: int = 0,
                         page_size: int = 25):
    """List or search saved resources (q = keywords, tag = filter); page=0 = the first `limit`, unpaged."""
    query = ListResourcesQuery(q=q, tag=tag, limit=min(limit, 1000), page=page, page_size=page_size)
    data = await request.app.state.container.mediator.send(query)
    return success_response(message="Resources", data=data)
