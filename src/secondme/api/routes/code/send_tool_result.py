"""POST /code/tool-results/{call_id} - the VS Code extension answers an editor tool call (file read, edit accepted or rejected...)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.code.commands.send_tool_result import SendToolResultCommand
from secondme.application.code.dto import ToolResultDTO

router = APIRouter(prefix="/code", tags=["code"])


@router.post("/tool-results/{call_id}")
async def send_tool_result(call_id: str, payload: ToolResultDTO, request: Request):
    """The running chat continues with this result."""
    data = await request.app.state.container.mediator.send(SendToolResultCommand(call_id=call_id, **payload.model_dump()))
    return success_response(message="Result received", data=data)
