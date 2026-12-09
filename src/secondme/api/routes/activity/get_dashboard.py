"""GET /activity/dashboard - Get dashboard."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.activity.queries import DashboardQuery

router = APIRouter(prefix="/activity", tags=["activity"])


@router.get("/dashboard")
async def get_dashboard(request: Request, days: int = 14):
    data = await request.app.state.container.mediator.send(DashboardQuery(days=max(1, min(days, 90))))
    return success_response(message="Dashboard", data=data)
