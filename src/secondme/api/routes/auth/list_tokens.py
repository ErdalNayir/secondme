"""GET /auth/tokens - List tokens."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.identity import identity_service
from secondme.application.common.views import to_view

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/tokens")
async def list_tokens(request: Request):
    tokens = await identity_service(request).list_tokens(request.state.user)
    return success_response(message="Tokens", data={"items": [to_view(t, exclude=("token_hash",)) for t in tokens]})
