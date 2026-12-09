"""GET /admin/users - List users."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.identity import identity_service, require_admin

router = APIRouter(prefix="/admin", tags=["workspaces"])


@router.get("/users")
async def list_users(request: Request):
    require_admin()
    users = await identity_service(request).list_users()
    return success_response(message="Users", data={"items": [
        {"id": u.id, "email": u.email, "name": u.name, "is_admin": u.is_admin, "is_active": u.is_active,
         "last_login_at": u.last_login_at.isoformat() + "Z" if u.last_login_at else None} for u in users]})
