"""GET /audit - the workspace's audit log (owners), newest first; system=true for admins."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.audit.queries.list_audit_events import ListAuditEventsQuery

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("")
async def list_audit_events(request: Request, page: int = 1, page_size: int = 25, action: str = "", outcome: str = "",
                            system: bool = False, actor: str = ""):
    query = ListAuditEventsQuery(page=page, page_size=page_size, action=action, outcome=outcome, system=system,
                                 actor=actor)
    data = await request.app.state.container.mediator.send(query)
    return success_response(message="Audit log", data=data)
