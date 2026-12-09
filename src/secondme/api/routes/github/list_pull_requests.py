"""GET /connectors/github/pulls - List pull requests."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, github_client

router = APIRouter(prefix="/connectors/github", tags=["connections"])


@router.get("/pulls")
async def list_pull_requests(request: Request, repo: str, state: str = "open", connection: str = ""):
    data = await call_service((await github_client(request, connection)).pull_requests(repo, state))
    return success_response(message="Pull requests", data={"items": data})
