"""POST /activity - Used by Claude Code hooks (prompt / session_start) to log work history."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.activity.dto import ActivityDTO

router = APIRouter(prefix="/activity", tags=["activity"])


@router.post("")
async def record_activity(payload: ActivityDTO, request: Request):
    """Used by Claude Code hooks (prompt / session_start) to log work history."""
    from secondme.application.activity.commands import RecordActivityCommand

    await request.app.state.container.mediator.send(RecordActivityCommand(**payload.model_dump()))
    return success_response(message="Recorded")
