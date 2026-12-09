"""POST /connectors/devops/pulls - Create pull request."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import call_service, devops_client
from secondme.application.connectors.dto import DevOpsPullDTO

router = APIRouter(prefix="/connectors/devops", tags=["connections"])


@router.post("/pulls")
async def create_pull_request(payload: DevOpsPullDTO, request: Request):
    client, project = await devops_client(request, payload.connection, payload.project)
    created = await call_service(client.create_pull_request(project, payload.repo, payload.source, payload.target,
                                                   payload.title, payload.description))
    await request.app.state.container.activity.record("devops_pr_created", f"{project}/{payload.repo} !{created['id']}",
                                                      url=created["url"])
    await request.app.state.container.audit.record("devops_pr_created", f"{project}/{payload.repo} !{created['id']}",
                                                   url=created["url"])
    return success_response(message="Pull request opened", data=created)
