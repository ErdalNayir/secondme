"""GET /tools/custom - the tools you and your workspace added."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.automation.queries.list_custom_tools import ListCustomToolsQuery

router = APIRouter(prefix="/tools/custom", tags=["tools"])


@router.get("")
async def list_custom_tools(request: Request):
    data = await request.app.state.container.mediator.send(ListCustomToolsQuery())
    return success_response(message="Tools", data=data)
