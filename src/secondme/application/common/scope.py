"""Request scope: who is acting, in which workspace, with which role.

Set once per request (auth middleware), per MCP call, per hook or per background
job, and read by every workspace-scoped repository. Repositories *fail closed*:
without a scope they refuse to read or write, so no code path can leak data
across workspaces by forgetting a filter.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

ROLE_OWNER = "owner"
ROLE_EDITOR = "editor"
ROLE_VIEWER = "viewer"
ROLES = (ROLE_OWNER, ROLE_EDITOR, ROLE_VIEWER)


@dataclass(frozen=True, slots=True)
class Scope:
    user_id: str
    workspace_id: str
    role: str = ROLE_VIEWER
    is_admin: bool = False
    email: str = ""

    @property
    def can_write(self) -> bool:
        return self.role in (ROLE_OWNER, ROLE_EDITOR)

    @property
    def is_owner(self) -> bool:
        return self.role == ROLE_OWNER


class ScopeError(PermissionError):
    """Raised when workspace data is touched without a scope."""


_current: ContextVar[Scope | None] = ContextVar("secondme_scope", default=None)


def current_scope() -> Scope:
    scope = _current.get()
    if scope is None:
        raise ScopeError("No workspace scope set for this operation")
    return scope


def try_scope() -> Scope | None:
    return _current.get()


@contextmanager
def use_scope(scope: Scope) -> Iterator[Scope]:
    token = _current.set(scope)
    try:
        yield scope
    finally:
        _current.reset(token)


def set_scope(scope: Scope | None):
    """Low-level setter (ASGI middleware); returns a token for reset_scope()."""
    return _current.set(scope)


def reset_scope(token) -> None:
    _current.reset(token)


_client_ip: ContextVar[str] = ContextVar("secondme_client_ip", default="")


def current_ip() -> str:
    """The caller's IP address (audit log); "" outside a request."""
    return _client_ip.get()


def set_client_ip(ip: str):
    return _client_ip.set(ip or "")


def reset_client_ip(token) -> None:
    _client_ip.reset(token)
