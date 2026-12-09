"""PUT /connections/microsoft/app - admin: store SecondMe's Microsoft app (once, for everyone)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.connectors.commands.set_microsoft_app import SetMicrosoftAppCommand
from secondme.application.connectors.dto import MicrosoftAppDTO

router = APIRouter(prefix="/connections", tags=["connections"])


@router.put("/microsoft/app")
async def set_microsoft_app(payload: MicrosoftAppDTO, request: Request):
    data = await request.app.state.container.mediator.send(SetMicrosoftAppCommand(**payload.model_dump()))
    return success_response(message="Microsoft sign-in updated", data=data)
