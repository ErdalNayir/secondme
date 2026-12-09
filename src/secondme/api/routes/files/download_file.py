"""GET /files/download/{name} - download / show one of your files (charts appear in the chat this way)."""

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from secondme.application.files.queries.get_file_path import GetFilePathQuery

router = APIRouter(prefix="/files", tags=["files"])

INLINE = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".txt", ".csv"}


@router.get("/download/{name}")
async def download_file(name: str, request: Request):
    path = await request.app.state.container.mediator.send(GetFilePathQuery(name=name))
    disposition = "inline" if path.suffix.lower() in INLINE else "attachment"
    # SVG / HTML could run scripts in our origin: always download those
    return FileResponse(path, filename=path.name, content_disposition_type=disposition,
                        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store",
                                 "Content-Security-Policy": "sandbox"})
