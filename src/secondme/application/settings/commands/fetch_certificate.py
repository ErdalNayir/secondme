"""Fetch-certificate use case: read the TLS certificate a provider presents so the owner can check
its fingerprint and pin it (self-signed servers, private CAs such as HPE PCAI)."""

from dataclasses import dataclass
from typing import ClassVar

from corewishlib.cqrs import Command
from corewishlib.exceptions import BusinessException

from secondme.application.common.interfaces import ICertificateInspector


@dataclass(slots=True)
class FetchCertificateCommand(Command):
    owner_only: ClassVar[bool] = True  # only owners configure providers
    audit: ClassVar[bool] = False  # reads, changes nothing
    url: str


class FetchCertificateHandler:
    def __init__(self, inspector: ICertificateInspector):
        self._inspector = inspector

    async def handle(self, command: FetchCertificateCommand) -> dict:
        try:
            return await self._inspector.fetch(command.url)
        except ValueError as exc:
            raise BusinessException(str(exc)) from exc
