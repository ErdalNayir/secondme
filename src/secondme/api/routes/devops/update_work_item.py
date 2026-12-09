"""PATCH /connectors/devops/work-items/{item_id} - Update work item."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, devops_client
from secondme.application.connectors.dto import WorkItemUpdateDTO

router = APIRouter(prefix="/connectors/devops", tags=["connections"])


@router.patch("/work-items/{item_id}")
async def update_work_item(item_id: int, payload: WorkItemUpdateDTO, request: Request):
    client, _ = await devops_client(request, payload.connection, need_project=False)
    item = await call_service(client.update_work_item(item_id, payload.state, payload.comment))
    await request.app.state.container.activity.record("devops_item_updated", f"#{item_id} {item.get('title', '')}",
                                                      state=payload.state, commented=bool(payload.comment))
    await request.app.state.container.audit.record("devops_item_updated", f"#{item_id} {item.get('title', '')}",
                                                   state=payload.state, commented=bool(payload.comment))
    return success_response(message="Work item updated", data=item)
