"""Shared request helpers for the connectors endpoints."""

from fastapi import Request

from corewishlib.exceptions import BusinessException, CommonException

CALLBACK_PATH = "/connections/oauth/google/callback"


def connector_service(request: Request):
    return request.app.state.container.connectors


async def call_service(coro):
    """Service errors (bad token, no access, 404...) -> 400 with the service's message."""
    try:
        return await coro
    except CommonException:
        raise
    except Exception as exc:
        raise BusinessException(str(exc)[:600]) from exc


def google_redirect_uri(request: Request) -> str:
    settings = request.app.state.container.settings
    base = (settings.PUBLIC_URL or str(request.base_url)).rstrip("/")
    return f"{base}{settings.API_PREFIX}{CALLBACK_PATH}"


async def github_client(request: Request, connection: str):
    return await connector_service(request).use("github", connection)


async def devops_client(request: Request, connection: str, project: str = "", need_project: bool = True):
    svc = connector_service(request)
    client = await svc.use("azure_devops", connection)
    project = project or (await svc.pick("azure_devops", connection)).config.get("default_project", "")
    if need_project and not project:
        raise BusinessException("Choose an Azure DevOps project")
    return client, project


async def google_client(request: Request, connection: str):
    return await connector_service(request).use("google", connection)


MICROSOFT_CALLBACK_PATH = "/connections/oauth/microsoft/callback"


def microsoft_redirect_uri(request: Request) -> str:
    """Desktop: http://localhost:<port>/... (Microsoft accepts loopback 'localhost' for desktop apps).
    Server: PUBLIC_URL (register it as a Web redirect URI)."""
    settings = request.app.state.container.settings
    if settings.PUBLIC_URL:
        base = settings.PUBLIC_URL.rstrip("/")
    else:
        port = request.url.port or settings.PORT
        base = f"http://localhost:{port}" if not settings.is_server else str(request.base_url).rstrip("/")
    return f"{base}{settings.API_PREFIX}{MICROSOFT_CALLBACK_PATH}"
