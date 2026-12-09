"""GET /notifications - your latest notifications and how many are unread."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.notifications.queries.list_notifications import ListNotificationsQuery

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(request: Request, unread_only: bool = False, limit: int = 30):
    query = ListNotificationsQuery(unread_only=unread_only, limit=limit)
    data = await request.app.state.container.mediator.send(query)
    return success_response(message="Notifications", data=data)
