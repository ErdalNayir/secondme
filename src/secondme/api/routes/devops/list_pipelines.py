"""GET /connectors/devops/pipelines - List pipelines."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, devops_client

router = APIRouter(prefix="/connectors/devops", tags=["connections"])


@router.get("/pipelines")
async def list_pipelines(request: Request, project: str = "", connection: str = ""):
    client, project = await devops_client(request, connection, project)
    return success_response(message="Pipelines", data={"items": await call_service(client.pipelines(project))})
