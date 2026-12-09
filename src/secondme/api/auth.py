"""Authentication middleware (pure ASGI).

Every /api/v1 request except the public /auth endpoints must carry either
  * the session cookie set by /auth/login (browser / desktop window), or
  * `Authorization: Bearer <token>` — a session JWT or a personal access token
    (Claude Code, VS Code, hooks, the runner).
The workspace comes from the `X-Workspace` header (default: the personal one).

CSRF: cookie-authenticated state-changing requests must send
`X-Requested-With: secondme` — a custom header other sites cannot add without a
CORS preflight that this server refuses.
"""

from __future__ import annotations

import json

from starlette.datastructures import Headers
from starlette.requests import cookie_parser

from corewishlib.exceptions import CommonException

from secondme.application.common.scope import reset_client_ip, reset_scope, set_client_ip, set_scope

SESSION_COOKIE = "secondme_session"
PUBLIC_PATHS = {"/auth/status", "/auth/login", "/auth/register", "/auth/logout"}
# OAuth providers redirect the browser here (no session); the single-use state is the proof.
PUBLIC_EXACT_GET = {"/connections/oauth/google/callback", "/connections/oauth/microsoft/callback"}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class AuthMiddleware:
    def __init__(self, app, prefix: str):
        self.app = app
        self.prefix = prefix

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        sub = path[len(self.prefix):]
        public = sub in PUBLIC_PATHS or (scope.get("method") == "GET" and sub in PUBLIC_EXACT_GET)
        if scope["type"] != "http" or not path.startswith(self.prefix):
            await self.app(scope, receive, send)
            return
        ip_token = set_client_ip((scope.get("client") or ("",))[0])  # for the audit log
        try:
            await self._authenticated(scope, receive, send, public)
        finally:
            reset_client_ip(ip_token)

    async def _authenticated(self, scope, receive, send, public: bool):
        if scope.get("method") == "OPTIONS" or public:
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        authorization = headers.get("authorization", "")
        credential, via_cookie = "", False
        if authorization.lower().startswith("bearer "):
            credential = authorization[7:].strip()
        else:
            credential = cookie_parser(headers.get("cookie", "")).get(SESSION_COOKIE, "")
            via_cookie = True
        if not credential:
            await _reply(send, 401, "Sign in required")
            return
        if via_cookie and scope["method"] not in SAFE_METHODS and headers.get("x-requested-with") != "secondme":
            await _reply(send, 403, "Missing CSRF header")
            return

        identity = scope["app"].state.container.identity
        try:
            user = await identity.authenticate(credential)
            request_scope = await identity.scope_for(user, headers.get("x-workspace") or None)
        except CommonException as exc:
            await _reply(send, exc.status_code, exc.detail)
            return

        scope.setdefault("state", {})["user"] = user
        token = set_scope(request_scope)
        try:
            await self.app(scope, receive, send)
        finally:
            reset_scope(token)


async def _reply(send, status: int, message: str) -> None:
    body = json.dumps({"success": False, "error_code": status, "message": message, "detail": message}).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})
