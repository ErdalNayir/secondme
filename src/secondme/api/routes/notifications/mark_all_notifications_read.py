"""POST /notifications/read-all - mark every notification as read."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.notifications.commands.mark_all_notifications_read import MarkAllNotificationsReadCommand

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.post("/read-all")
async def mark_all_notifications_read(request: Request):
    data = await request.app.state.container.mediator.send(MarkAllNotificationsReadCommand())
    return success_response(message="All read", data=data)
