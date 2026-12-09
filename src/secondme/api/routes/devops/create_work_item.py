"""POST /connectors/devops/work-items - Create work item."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, devops_client
from secondme.application.connectors.dto import WorkItemDTO

router = APIRouter(prefix="/connectors/devops", tags=["connections"])


@router.post("/work-items")
async def create_work_item(payload: WorkItemDTO, request: Request):
    client, project = await devops_client(request, payload.connection, payload.project)
    item = await call_service(client.create_work_item(project, payload.title, payload.item_type, payload.description))
    await request.app.state.container.activity.record("devops_item_created", f"#{item['id']} {payload.title}",
                                                      url=item["url"])
    await request.app.state.container.audit.record("devops_item_created", f"#{item['id']} {payload.title}",
                                                   url=item["url"])
    return success_response(message="Work item created", data=item)
