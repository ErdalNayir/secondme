"""POST /auth/tokens - The plaintext token is returned ONCE — only its hash is stored."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.identity import identity_service
from secondme.application.common.views import to_view
from secondme.application.identity.dto import TokenDTO

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/tokens")
async def create_token(payload: TokenDTO, request: Request):
    """The plaintext token is returned ONCE — only its hash is stored."""
    token, plaintext = await identity_service(request).create_token(request.state.user, payload.name)
    return success_response(message="Token created", data={**to_view(token, exclude=("token_hash",)), "token": plaintext})
