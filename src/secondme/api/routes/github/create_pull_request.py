"""POST /connectors/github/pulls - Create pull request."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, github_client
from secondme.application.connectors.dto import GitHubPullDTO

router = APIRouter(prefix="/connectors/github", tags=["connections"])


@router.post("/pulls")
async def create_pull_request(payload: GitHubPullDTO, request: Request):
    created = await call_service((await github_client(request, payload.connection)).create_pull_request(
        payload.repo, payload.title, payload.head, payload.base, payload.body))
    await request.app.state.container.activity.record("github_pr_created", f"{payload.repo}#{created['number']}: "
                                                      f"{payload.title}", url=created["url"])
    await request.app.state.container.audit.record("github_pr_created", f"{payload.repo}#{created['number']}: "
                                                   f"{payload.title}", url=created["url"])
    return success_response(message="Pull request opened", data=created)
