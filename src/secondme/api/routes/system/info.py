"""GET /system/info - service metadata and integration health."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/info")
async def get_system_info(request: Request):
    """Report service name/version plus the health of optional integrations."""
    container = request.app.state.container
    return success_response(
        message="System information retrieved successfully",
        data={
            "service": container.settings.APP_NAME,
            "version": container.settings.APP_VERSION,
            "debug": container.settings.DEBUG,
            "integrations": container.integration_summary(),
            "health": container.health_tracker.summary(),
        },
    )
