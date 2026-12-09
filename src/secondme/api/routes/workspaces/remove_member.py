"""DELETE /workspaces/current/members/{user_id} - Remove member."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.identity import identity_service
from secondme.application.common.scope import current_scope

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.delete("/current/members/{user_id}")
async def remove_member(user_id: str, request: Request):
    await identity_service(request).remove_member(current_scope(), user_id)
    return success_response(message="Member removed")
