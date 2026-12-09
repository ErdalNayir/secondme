"""GET /auth/me - Me."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.identity import identity_service, user_view
from secondme.application.common.scope import current_scope

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me")
async def me(request: Request):
    user = request.state.user
    scope = current_scope()
    return success_response(message="Me", data={
        "user": user_view(user),
        "workspace": {"id": scope.workspace_id, "role": scope.role},
        "workspaces": await identity_service(request).my_workspaces(user),
    })
