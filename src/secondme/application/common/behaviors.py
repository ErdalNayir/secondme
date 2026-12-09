"""Pipeline behaviors specific to SecondMe."""

from collections.abc import Awaitable, Callable
from typing import Any

from corewishlib.cqrs import Command, PipelineBehavior
from corewishlib.exceptions import AuthorizationException, BusinessException, CommonException, ServiceUnavailableException

from secondme.application.common.scope import current_scope, try_scope

_PROVIDER_MODULES = ("anthropic", "openai", "httpx", "httpcore")


class ProviderErrorBehavior(PipelineBehavior):
    """Turns LLM-provider failures (bad key, unknown model, server down) into a
    clear 503 the UI can show, instead of a generic 500 — and raises an alarm (once per 30 min)."""

    def __init__(self, notifier=None):
        self._notifier = notifier

    async def handle(self, message: Any, next_handler: Callable[[], Awaitable[Any]]) -> Any:
        try:
            return await next_handler()
        except CommonException:
            raise
        except Exception as exc:
            if type(exc).__module__.split(".")[0] in _PROVIDER_MODULES:
                text = f"{type(exc).__name__}: {str(exc)[:300]}"
                if "CERTIFICATE_VERIFY_FAILED" in repr(exc.__cause__ or exc.__context__ or exc):
                    text = "The server's TLS certificate isn't trusted — edit the provider and pin its certificate."
                scope = try_scope()
                if self._notifier and scope:
                    await self._notifier.notify(scope.user_id, "error", "AI model provider failed", text, "#/settings",
                                                scope.workspace_id, dedupe_minutes=30)
                raise ServiceUnavailableException(f"AI provider error — check Settings. {text}") from exc
            raise


class PermissionBehavior(PipelineBehavior):
    """Role checks for every command, in one place.

    * viewers can only run queries;
    * commands marked `owner_only = True` (model providers, AI defaults) need the workspace owner;
    * commands marked `local_only = True` (they read/write the machine's own ~/.claude, VS Code
      config, ...) and worker runs on a folder are refused on a shared server — there they
      run on the user's own computer (secondme-client / runner).
    """

    def __init__(self, is_server: bool):
        self._is_server = is_server

    async def handle(self, message: Any, next_handler: Callable[[], Awaitable[Any]]) -> Any:
        if isinstance(message, Command) and not getattr(type(message), "personal", False):
            scope = current_scope()
            if not scope.can_write:
                raise AuthorizationException("Viewers can't change anything in this workspace")
            if getattr(type(message), "owner_only", False) and not scope.is_owner:
                raise AuthorizationException("Only the workspace owner can do this")
            if self._is_server and getattr(type(message), "local_only", False):
                raise BusinessException("Not available on a shared server — run `secondme-client` on your computer")
            if self._is_server and getattr(message, "workdir", "") and not getattr(message, "runner_id", ""):
                raise BusinessException("On a shared server, worker agents run on your computer: pick one of your runners "
                                        "(start it with `secondme-client runner`)")
        return await next_handler()
