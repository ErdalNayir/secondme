"""GET /approvals - actions waiting for your approval (e.g. an email an agent wants to send)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.approvals.queries.list_approvals import ListApprovalsQuery

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.get("")
async def list_approvals(request: Request):
    data = await request.app.state.container.mediator.send(ListApprovalsQuery())
    return success_response(message="Approvals", data=data)
