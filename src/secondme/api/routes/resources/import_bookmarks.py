"""POST /resources/import/bookmarks - Import a browser bookmarks export (.html from Chrome/Edge/Firefox/Safari)."""

from fastapi import APIRouter, Request, UploadFile

from corewishlib.responses import success_response

from secondme.application.knowledge.commands import ImportBookmarksCommand

router = APIRouter(prefix="/resources", tags=["knowledge"])


@router.post("/import/bookmarks")
async def import_bookmarks(file: UploadFile, request: Request):
    """Import a browser bookmarks export (.html from Chrome/Edge/Firefox/Safari)."""
    html = (await file.read()).decode("utf-8", errors="ignore")
    data = await request.app.state.container.mediator.send(ImportBookmarksCommand(html=html))
    return success_response(message="Bookmarks imported", data=data)
