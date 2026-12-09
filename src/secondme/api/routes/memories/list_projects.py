"""GET /memories/projects - List projects."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.memory.use_cases import ListProjectsQuery

router = APIRouter(prefix="/memories", tags=["memory"])


@router.get("/projects")
async def list_projects(request: Request):
    return success_response(message="Projects", data={"items": await request.app.state.container.mediator.send(ListProjectsQuery())})
