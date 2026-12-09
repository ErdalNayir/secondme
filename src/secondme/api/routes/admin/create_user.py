"""POST /admin/users - Create user."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.identity import identity_service, require_admin
from secondme.application.identity.dto import NewUserDTO

router = APIRouter(prefix="/admin", tags=["workspaces"])


@router.post("/users")
async def create_user(payload: NewUserDTO, request: Request):
    require_admin()
    identity = identity_service(request)
    user = await identity.register(payload.email, payload.password, payload.name, by_admin=True)
    if payload.is_admin:
        await identity.set_user_flags(user.id, None, True)
    return success_response(message="User created", data={"id": user.id, "email": user.email})
