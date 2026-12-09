"""GET /connectors/devops/pulls - List pull requests."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, devops_client

router = APIRouter(prefix="/connectors/devops", tags=["connections"])


@router.get("/pulls")
async def list_pull_requests(request: Request, project: str = "", status: str = "active", connection: str = ""):
    client, project = await devops_client(request, connection, project)
    return success_response(message="Pull requests", data={"items": await call_service(client.pull_requests(project, status))})
