"""POST /approvals/{action_id}/approve - yes: run the prepared action."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.approvals.commands.approve_action import ApproveActionCommand

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.post("/{action_id}/approve")
async def approve_action(action_id: str, request: Request):
    data = await request.app.state.container.mediator.send(ApproveActionCommand(action_id=action_id))
    return success_response(message="Approved", data=data)
