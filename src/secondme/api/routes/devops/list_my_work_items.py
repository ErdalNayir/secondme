"""GET /connectors/devops/work-items - List my work items."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, devops_client

router = APIRouter(prefix="/connectors/devops", tags=["connections"])


@router.get("/work-items")
async def list_my_work_items(request: Request, project: str = "", connection: str = ""):
    client, project = await devops_client(request, connection, project, need_project=False)
    return success_response(message="Work items", data={"items": await call_service(client.my_work_items(project))})
