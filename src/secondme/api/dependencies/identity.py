"""Shared request helpers for the identity endpoints."""

from fastapi import Request, Response

from corewishlib.exceptions import AuthorizationException

from secondme.api.auth import SESSION_COOKIE
from secondme.application.common.scope import current_scope


def identity_service(request: Request):
    return request.app.state.container.identity


def user_view(user) -> dict:
    return {"id": user.id, "email": user.email, "name": user.name, "is_admin": user.is_admin}


def set_session_cookie(request: Request, response: Response, token: str) -> None:
    settings = request.app.state.container.settings
    response.set_cookie(SESSION_COOKIE, token, max_age=settings.SESSION_DAYS * 86400, httponly=True,
                        samesite="strict", secure=request.url.scheme == "https", path="/")


def require_admin() -> None:
    if not current_scope().is_admin:
        raise AuthorizationException("Admins only")
