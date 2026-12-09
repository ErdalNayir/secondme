"""POST /brain/build/apply - Create the skills, agents and team of a (reviewed) blueprint."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.brain.commands import ApplyBlueprintCommand
from secondme.application.brain.dto import BlueprintDTO

router = APIRouter(prefix="/brain", tags=["brain"])


@router.post("/build/apply")
async def apply_build(payload: BlueprintDTO, request: Request):
    """Create the skills, agents and team of a (reviewed) blueprint."""
    data = await request.app.state.container.mediator.send(ApplyBlueprintCommand(blueprint=payload.blueprint))
    return success_response(message="Created", data=data)
