"""POST /notifications/{notification_id}/read - mark one notification as read."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.notifications.commands.mark_notification_read import MarkNotificationReadCommand

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.post("/{notification_id}/read")
async def mark_notification_read(notification_id: str, request: Request):
    data = await request.app.state.container.mediator.send(MarkNotificationReadCommand(notification_id=notification_id))
    return success_response(message="Read", data=data)
