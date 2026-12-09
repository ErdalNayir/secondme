"""GET /connectors/google/drive - Drive search."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, google_client

router = APIRouter(prefix="/connectors/google", tags=["connections"])


@router.get("/drive")
async def drive_search(request: Request, q: str, limit: int = 10, connection: str = ""):
    data = await call_service((await google_client(request, connection)).drive_search(q, max(1, min(limit, 50))))
    return success_response(message="Files", data={"items": data})
