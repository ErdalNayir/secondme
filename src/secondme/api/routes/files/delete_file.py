"""DELETE /files/{name} - remove one of your files."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.files.commands.delete_file import DeleteFileCommand

router = APIRouter(prefix="/files", tags=["files"])


@router.delete("/{name}")
async def delete_file(name: str, request: Request):
    data = await request.app.state.container.mediator.send(DeleteFileCommand(name=name))
    return success_response(message="Deleted", data=data)
