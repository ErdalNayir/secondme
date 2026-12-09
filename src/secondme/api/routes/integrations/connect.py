"""POST /integrations/{target} - target: claude-code (MCP server) | vscode (MCP server) | hooks (Claude Code session memory)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.integrations.dto import ToggleDTO
from secondme.application.integrations.use_cases import ConnectCommand

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.post("/{target}")
async def connect(target: str, payload: ToggleDTO, request: Request):
    """target: claude-code (MCP server) | vscode (MCP server) | hooks (Claude Code session memory)."""
    data = await request.app.state.container.mediator.send(ConnectCommand(target=target, enabled=payload.enabled))
    return success_response(message="Done", data=data)
