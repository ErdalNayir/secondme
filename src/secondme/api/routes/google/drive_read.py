"""GET /connectors/google/drive/{file_id} - Drive read."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, google_client

router = APIRouter(prefix="/connectors/google", tags=["connections"])


@router.get("/drive/{file_id}")
async def drive_read(file_id: str, request: Request, connection: str = ""):
    return success_response(message="File", data=await call_service((await google_client(request, connection)).drive_read(file_id)))
