"""Get-Microsoft-app use case: is "Sign in with Microsoft" (Outlook, Calendar, OneDrive) set up?"""

from dataclasses import dataclass

from corewishlib.cqrs import Query

from secondme.application.connectors.service import ConnectorService


@dataclass(slots=True)
class GetMicrosoftAppQuery(Query):
    pass


class GetMicrosoftAppHandler:
    def __init__(self, connectors: ConnectorService):
        self._connectors = connectors

    async def handle(self, query: GetMicrosoftAppQuery) -> dict:
        app = self._connectors.microsoft_app.get() if self._connectors.microsoft_app else None
        if app is None:
            return {"configured": False, "source": "", "client_id": "", "tenant": ""}
        return {"configured": True, "source": app["source"], "client_id": app["client_id"], "tenant": app["tenant"]}
