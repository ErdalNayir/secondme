"""GET /activity - List activity."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.activity.queries import ActivityFeedQuery

router = APIRouter(prefix="/activity", tags=["activity"])


@router.get("")
async def list_activity(request: Request, limit: int = 50, kind: str = ""):
    data = await request.app.state.container.mediator.send(ActivityFeedQuery(limit=min(limit, 500), kind=kind))
    return success_response(message="Activity", data={"items": data})
