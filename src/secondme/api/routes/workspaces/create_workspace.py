"""POST /workspaces - Create workspace."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.identity import identity_service
from secondme.application.identity.dto import WorkspaceDTO

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.post("")
async def create_workspace(payload: WorkspaceDTO, request: Request):
    workspace = await identity_service(request).create_workspace(request.state.user, payload.name)
    return success_response(message="Workspace created", data={"id": workspace.id, "name": workspace.name})
