"""GET /connectors/devops/projects - List projects."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, devops_client

router = APIRouter(prefix="/connectors/devops", tags=["connections"])


@router.get("/projects")
async def list_projects(request: Request, connection: str = ""):
    client, _ = await devops_client(request, connection, need_project=False)
    return success_response(message="Projects", data={"items": await call_service(client.projects())})
