"""POST /brain/build/plan - Describe what you want to create -> a blueprint (skills + agents + team) to review."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.brain.commands import GenerateBlueprintCommand
from secondme.application.brain.dto import DescribeDTO

router = APIRouter(prefix="/brain", tags=["brain"])


@router.post("/build/plan")
async def plan_build(payload: DescribeDTO, request: Request):
    """Describe what you want to create -> a blueprint (skills + agents + team) to review."""
    data = await request.app.state.container.mediator.send(GenerateBlueprintCommand(description=payload.description))
    return success_response(message="Blueprint ready", data=data)
