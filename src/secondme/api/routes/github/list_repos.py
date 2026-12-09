"""GET /connectors/github/repos - List repos."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, github_client

router = APIRouter(prefix="/connectors/github", tags=["connections"])


@router.get("/repos")
async def list_repos(request: Request, connection: str = ""):
    return success_response(message="Repositories", data={"items": await call_service((await github_client(request, connection)).repos())})
