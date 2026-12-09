"""POST /auth/password - Change password."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.identity import identity_service
from secondme.application.identity.dto import PasswordDTO

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/password")
async def change_password(payload: PasswordDTO, request: Request):
    await identity_service(request).change_password(request.state.user, payload.current, payload.new)
    return success_response(message="Password changed")
