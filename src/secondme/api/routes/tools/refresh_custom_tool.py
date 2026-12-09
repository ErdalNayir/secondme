"""POST /tools/custom/{tool_id}/refresh - re-read an MCP server's tools."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.automation.commands.refresh_custom_tool import RefreshCustomToolCommand

router = APIRouter(prefix="/tools/custom", tags=["tools"])


@router.post("/{tool_id}/refresh")
async def refresh_custom_tool(tool_id: str, request: Request):
    data = await request.app.state.container.mediator.send(RefreshCustomToolCommand(tool_id=tool_id))
    return success_response(message="Tool list refreshed", data=data)
