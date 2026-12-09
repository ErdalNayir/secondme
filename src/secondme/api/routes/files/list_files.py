"""GET /files - your uploaded and generated files."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.files.queries.list_files import ListFilesQuery

router = APIRouter(prefix="/files", tags=["files"])


@router.get("")
async def list_files(request: Request):
    data = await request.app.state.container.mediator.send(ListFilesQuery())
    return success_response(message="Files", data=data)
