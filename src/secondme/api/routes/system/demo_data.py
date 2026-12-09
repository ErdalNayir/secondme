"""POST /system/demo-data - load a few well-known AI/dev tools to try the app with."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.infrastructure.database.session import SessionLocal
from secondme.infrastructure.seeding.seeders import seed_demo_resources

router = APIRouter(prefix="/system", tags=["system"])


@router.post("/demo-data")
async def load_demo_data(request: Request):
    with SessionLocal() as session:
        seed_demo_resources(session, request.app.state.container.settings)
        session.commit()
    return success_response(message="Demo resources loaded")
