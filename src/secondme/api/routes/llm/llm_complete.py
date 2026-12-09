"""POST /llm/complete - One model call with the workspace's provider and key (used by the runner's built-in coder),."""

from fastapi import APIRouter, Request

from corewishlib.exceptions import AuthorizationException
from corewishlib.responses import success_response

from secondme.application.common.llm_wire import message_from_wire, response_to_wire, tool_from_wire
from secondme.application.common.scope import current_scope
from secondme.application.jobs.dto import CompleteDTO

router = APIRouter(prefix="/llm", tags=["jobs"])


@router.post("/complete")
async def llm_complete(payload: CompleteDTO, request: Request):
    """One model call with the workspace's provider and key (used by the runner's built-in coder),
    so API keys never leave the server."""
    if not current_scope().can_write:
        raise AuthorizationException("Viewers can't run models in this workspace")
    model = request.app.state.container.models.get_model(payload.provider_id or None)
    response = await model.complete([message_from_wire(m) for m in payload.messages],
                                    tools=[tool_from_wire(t) for t in payload.tools], system=payload.system)
    return success_response(message="Completed", data=response_to_wire(response))
