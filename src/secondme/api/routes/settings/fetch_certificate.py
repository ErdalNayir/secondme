"""POST /settings/providers/certificate - show the TLS certificate a provider's server presents (to pin it)."""

from fastapi import APIRouter, Request

from corewishlib.responses import success_response

from secondme.application.settings.commands.fetch_certificate import FetchCertificateCommand
from secondme.application.settings.dto import CertificateFetchDTO

router = APIRouter(prefix="/settings", tags=["settings"])


@router.post("/providers/certificate")
async def fetch_certificate(payload: CertificateFetchDTO, request: Request):
    data = await request.app.state.container.mediator.send(FetchCertificateCommand(url=payload.url))
    return success_response(message="Certificate", data=data)
