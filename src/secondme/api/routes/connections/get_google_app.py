"""GET /connections/google/app - is one-click "Sign in with Google" set up?"""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.connectors.queries.get_google_app import GetGoogleAppQuery

router = APIRouter(prefix="/connections", tags=["connections"])


@router.get("/google/app")
async def get_google_app(request: Request):
    data = await request.app.state.container.mediator.send(GetGoogleAppQuery())
    return success_response(message="Google sign-in", data=data)
