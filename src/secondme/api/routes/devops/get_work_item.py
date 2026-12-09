"""GET /connectors/devops/work-items/{item_id} - Get work item."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, devops_client

router = APIRouter(prefix="/connectors/devops", tags=["connections"])


@router.get("/work-items/{item_id}")
async def get_work_item(item_id: int, request: Request, connection: str = ""):
    client, _ = await devops_client(request, connection, need_project=False)
    return success_response(message="Work item", data=await call_service(client.work_item(item_id)))
