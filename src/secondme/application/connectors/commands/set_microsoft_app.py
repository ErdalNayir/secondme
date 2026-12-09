"""Set-Microsoft-app use case: an admin registers SecondMe in Entra ID once; then everyone signs in with one click."""

import re
from dataclasses import dataclass

from corewishlib.cqrs import Command
from corewishlib.exceptions import AuthorizationException, BusinessException

from secondme.application.common.scope import current_scope
from secondme.application.connectors.service import ConnectorService

_GUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


@dataclass(slots=True)
class SetMicrosoftAppCommand(Command):
    client_id: str = ""
    client_secret: str = ""
    tenant: str = ""
    clear: bool = False


class SetMicrosoftAppHandler:
    def __init__(self, connectors: ConnectorService):
        self._connectors = connectors

    async def handle(self, command: SetMicrosoftAppCommand) -> dict:
        if not current_scope().is_admin:
            raise AuthorizationException("Only an admin can set up Microsoft sign-in")
        app = self._connectors.microsoft_app
        try:
            if command.clear:
                app.clear()
                return {"configured": False}
            if not _GUID.match(command.client_id.strip()):
                raise BusinessException("Paste the Application (client) ID — a GUID like 1a2b3c4d-…")
            app.save(command.client_id, command.client_secret, command.tenant)
        except ValueError as exc:
            raise BusinessException(str(exc)) from exc
        return {"configured": True, "client_id": command.client_id.strip()}
