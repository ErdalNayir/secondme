"""GET /connectors/devops/repos - List repos."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, devops_client

router = APIRouter(prefix="/connectors/devops", tags=["connections"])


@router.get("/repos")
async def list_repos(request: Request, project: str = "", connection: str = ""):
    client, project = await devops_client(request, connection, project)
    return success_response(message="Repositories", data={"items": await call_service(client.repos(project)), "project": project})
