"""DELETE /auth/tokens/{token_id} - Revoke token."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.identity import identity_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.delete("/tokens/{token_id}")
async def revoke_token(token_id: str, request: Request):
    await identity_service(request).revoke_token(request.state.user, token_id)
    return success_response(message="Token revoked")
