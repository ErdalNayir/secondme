"""POST /files - upload files (Excel, CSV, PDF, Word, images...) for the brain to read and analyse."""

from fastapi import APIRouter, File, Request, UploadFile

from corewishlib.responses import success_response

from secondme.application.files.commands.upload_files import UploadFilesCommand

router = APIRouter(prefix="/files", tags=["files"])


@router.post("")
async def upload_files(request: Request, files: list[UploadFile] = File(...)):
    items = [(f.filename or "file", await f.read()) for f in files]
    data = await request.app.state.container.mediator.send(UploadFilesCommand(files=items))
    return success_response(message="Uploaded", data=data)
