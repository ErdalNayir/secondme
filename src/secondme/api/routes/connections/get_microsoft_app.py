"""GET /connections/microsoft/app - is "Sign in with Microsoft" set up?"""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import microsoft_redirect_uri
from secondme.application.connectors.queries.get_microsoft_app import GetMicrosoftAppQuery

router = APIRouter(prefix="/connections", tags=["connections"])


@router.get("/microsoft/app")
async def get_microsoft_app(request: Request):
    data = await request.app.state.container.mediator.send(GetMicrosoftAppQuery())
    return success_response(message="Microsoft sign-in", data={**data, "redirect_uri": microsoft_redirect_uri(request)})
