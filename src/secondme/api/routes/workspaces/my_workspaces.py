"""GET /workspaces - My workspaces."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.identity import identity_service
from secondme.application.common.scope import current_scope

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("")
async def my_workspaces(request: Request):
    items = await identity_service(request).my_workspaces(request.state.user)
    return success_response(message="Workspaces", data={"items": items, "current": current_scope().workspace_id})
