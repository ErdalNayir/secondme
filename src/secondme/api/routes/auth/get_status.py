"""GET /auth/status - Public: is this a fresh install (show sign-up) and is sign-up open?."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.build_info import BUILD

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/status")
async def get_status(request: Request):
    """Public: is this a fresh install (show sign-up) and is sign-up open?"""
    container = request.app.state.container
    return success_response(message="Status", data={
        "has_users": await container.identity.has_users(),
        "allow_signup": container.settings.ALLOW_SIGNUP,
        "deployment": "server" if container.settings.is_server else "local",
        "version": container.settings.APP_VERSION,
        "build": BUILD,  # the window restarts an older background server
    })
