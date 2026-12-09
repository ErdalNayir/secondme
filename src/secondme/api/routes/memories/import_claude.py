"""POST /memories/import/claude-code - Import Claude Code memory files (~/.claude/projects/*/memory/*.md)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.memory.use_cases import ImportClaudeMemoriesCommand

router = APIRouter(prefix="/memories", tags=["memory"])


@router.post("/import/claude-code")
async def import_claude(request: Request):
    """Import Claude Code memory files (~/.claude/projects/*/memory/*.md)."""
    return success_response(message="Imported", data=await request.app.state.container.mediator.send(ImportClaudeMemoriesCommand()))
