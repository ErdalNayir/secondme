"""GET /connectors/github/issues - List issues."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, github_client

router = APIRouter(prefix="/connectors/github", tags=["connections"])


@router.get("/issues")
async def list_issues(request: Request, repo: str, state: str = "open", connection: str = ""):
    data = await call_service((await github_client(request, connection)).issues(repo, state))
    return success_response(message="Issues", data={"items": data})
