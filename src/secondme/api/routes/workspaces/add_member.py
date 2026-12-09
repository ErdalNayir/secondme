"""POST /workspaces/current/members - Add member."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.identity import identity_service
from secondme.application.common.scope import current_scope
from secondme.application.identity.dto import MemberDTO

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.post("/current/members")
async def add_member(payload: MemberDTO, request: Request):
    data = await identity_service(request).add_member(current_scope(), payload.email, payload.role)
    return success_response(message="Member saved", data=data)
