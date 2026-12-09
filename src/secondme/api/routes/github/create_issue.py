"""POST /connectors/github/issues - Create issue."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, github_client
from secondme.application.connectors.dto import IssueDTO

router = APIRouter(prefix="/connectors/github", tags=["connections"])


@router.post("/issues")
async def create_issue(payload: IssueDTO, request: Request):
    created = await call_service((await github_client(request, payload.connection)).create_issue(payload.repo, payload.title, payload.body))
    await request.app.state.container.activity.record("github_issue_created", f"{payload.repo}#{created['number']}: "
                                                      f"{payload.title}", url=created["url"])
    await request.app.state.container.audit.record("github_issue_created", f"{payload.repo}#{created['number']}: "
                                                   f"{payload.title}", url=created["url"])
    return success_response(message="Issue created", data=created)
