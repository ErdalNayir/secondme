"""PUT /audit/retention - how many days this workspace keeps its audit log."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.audit.commands.set_audit_retention import SetAuditRetentionCommand
from secondme.application.audit.dto import AuditRetentionDTO

router = APIRouter(prefix="/audit", tags=["audit"])


@router.put("/retention")
async def set_audit_retention(payload: AuditRetentionDTO, request: Request):
    data = await request.app.state.container.mediator.send(SetAuditRetentionCommand(days=payload.days))
    return success_response(message="Retention saved", data=data)
