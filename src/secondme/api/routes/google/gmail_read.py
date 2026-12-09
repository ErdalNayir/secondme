"""GET /connectors/google/gmail/{message_id} - Gmail read."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, google_client

router = APIRouter(prefix="/connectors/google", tags=["connections"])


@router.get("/gmail/{message_id}")
async def gmail_read(message_id: str, request: Request, connection: str = ""):
    return success_response(message="Message", data=await call_service((await google_client(request, connection)).gmail_read(message_id)))
