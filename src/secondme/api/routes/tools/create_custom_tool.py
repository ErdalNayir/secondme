"""POST /tools/custom - add a Python, HTTP API or MCP server tool."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.automation.commands.create_custom_tool import CreateCustomToolCommand
from secondme.application.automation.dto import CustomToolDTO

router = APIRouter(prefix="/tools/custom", tags=["tools"])


@router.post("")
async def create_custom_tool(payload: CustomToolDTO, request: Request):
    data = await request.app.state.container.mediator.send(CreateCustomToolCommand(**payload.model_dump()))
    return success_response(message="Tool added", data=data)
