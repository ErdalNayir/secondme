"""GET /connectors/google/gmail - Gmail search."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, google_client

router = APIRouter(prefix="/connectors/google", tags=["connections"])


@router.get("/gmail")
async def gmail_search(request: Request, q: str = "newer_than:7d", limit: int = 10, connection: str = ""):
    data = await call_service((await google_client(request, connection)).gmail_search(q, max(1, min(limit, 25))))
    return success_response(message="Messages", data={"items": data})
