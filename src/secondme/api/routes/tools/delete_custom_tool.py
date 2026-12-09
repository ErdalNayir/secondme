"""DELETE /tools/custom/{tool_id} - remove a tool."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.automation.commands.delete_custom_tool import DeleteCustomToolCommand

router = APIRouter(prefix="/tools/custom", tags=["tools"])


@router.delete("/{tool_id}")
async def delete_custom_tool(tool_id: str, request: Request):
    data = await request.app.state.container.mediator.send(DeleteCustomToolCommand(tool_id=tool_id))
    return success_response(message="Tool removed", data=data)
