"""GET /memories/context - The briefing Claude Code / VS Code get for a project."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.memory.use_cases import ProjectContextQuery

router = APIRouter(prefix="/memories", tags=["memory"])


@router.get("/context")
async def project_context(request: Request, project: str = "", q: str = ""):
    """The briefing Claude Code / VS Code get for a project."""
    data = await request.app.state.container.mediator.send(ProjectContextQuery(project=project, q=q))
    return success_response(message="Context", data=data)
