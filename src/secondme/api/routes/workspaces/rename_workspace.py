"""PATCH /workspaces/current - Rename workspace."""

from fastapi import APIRouter, Request

from corewishlib.exceptions import AuthorizationException
from corewishlib.responses import success_response

from secondme.api.dependencies.identity import identity_service
from secondme.application.common.scope import current_scope
from secondme.application.identity.dto import WorkspaceDTO

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.patch("/current")
async def rename_workspace(payload: WorkspaceDTO, request: Request):
    scope = current_scope()
    if not scope.is_owner:
        raise AuthorizationException("Only owners can rename a workspace")
    identity = identity_service(request)
    workspace = await identity.get_workspace(scope.workspace_id)
    workspace.name = payload.name.strip()
    await identity.save_workspace(workspace)
    return success_response(message="Renamed", data={"id": workspace.id, "name": workspace.name})
