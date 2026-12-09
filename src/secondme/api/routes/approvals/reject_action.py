"""POST /approvals/{action_id}/reject - no: discard the prepared action."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.approvals.commands.reject_action import RejectActionCommand

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.post("/{action_id}/reject")
async def reject_action(action_id: str, request: Request):
    data = await request.app.state.container.mediator.send(RejectActionCommand(action_id=action_id))
    return success_response(message="Discarded", data=data)
