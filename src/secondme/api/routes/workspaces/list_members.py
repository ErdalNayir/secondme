"""GET /workspaces/current/members - List members."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.identity import identity_service
from secondme.application.common.scope import current_scope

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("/current/members")
async def list_members(request: Request):
    return success_response(message="Members", data={"items": await identity_service(request).members(current_scope().workspace_id)})
