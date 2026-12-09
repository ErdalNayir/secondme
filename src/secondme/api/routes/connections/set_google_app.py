"""PUT /connections/google/app - admin: store SecondMe's Google OAuth client (once, for everyone)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.connectors.commands.set_google_app import SetGoogleAppCommand
from secondme.application.connectors.dto import GoogleAppDTO

router = APIRouter(prefix="/connections", tags=["connections"])


@router.put("/google/app")
async def set_google_app(payload: GoogleAppDTO, request: Request):
    data = await request.app.state.container.mediator.send(SetGoogleAppCommand(**payload.model_dump()))
    return success_response(message="Google sign-in updated", data=data)
