"""POST /auth/logout - Logout."""

from fastapi import APIRouter, Response

from corewishlib.responses import success_response

from secondme.api.auth import SESSION_COOKIE

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE, path="/")
    return success_response(message="Signed out")
