"""GET /connectors/devops/pipelines/{pipeline_id}/runs - List pipeline runs."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, devops_client

router = APIRouter(prefix="/connectors/devops", tags=["connections"])


@router.get("/pipelines/{pipeline_id}/runs")
async def list_pipeline_runs(pipeline_id: int, request: Request, project: str = "", connection: str = ""):
    client, project = await devops_client(request, connection, project)
    return success_response(message="Runs", data={"items": await call_service(client.pipeline_runs(project, pipeline_id))})
