"""POST /auth/login - Login."""

from fastapi import APIRouter, Request, Response

from corewishlib.responses import success_response

from secondme.api.dependencies.identity import identity_service, set_session_cookie, user_view
from secondme.application.identity.dto import CredentialsDTO

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
async def login(payload: CredentialsDTO, request: Request, response: Response):
    identity = identity_service(request)
    user = await identity.login(payload.email, payload.password)
    token = identity.session_token(user)
    set_session_cookie(request, response, token)
    return success_response(message="Signed in", data={"user": user_view(user), "token": token})
