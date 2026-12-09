"""PATCH /tools/custom/{tool_id} - enable / disable or change a tool."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.automation.commands.update_custom_tool import UpdateCustomToolCommand
from secondme.application.automation.dto import CustomToolUpdateDTO

router = APIRouter(prefix="/tools/custom", tags=["tools"])


@router.patch("/{tool_id}")
async def update_custom_tool(tool_id: str, payload: CustomToolUpdateDTO, request: Request):
    data = await request.app.state.container.mediator.send(UpdateCustomToolCommand(tool_id=tool_id, **payload.model_dump()))
    return success_response(message="Tool updated", data=data)
