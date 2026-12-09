"""GET /integrations - Get status."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.integrations.use_cases import IntegrationStatusQuery

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("")
async def get_status(request: Request):
    return success_response(message="Integrations", data=await request.app.state.container.mediator.send(IntegrationStatusQuery()))
