"""Get-Google-app use case: is one-click "Sign in with Google" set up? (never returns the secret)"""

from dataclasses import dataclass

from corewishlib.cqrs import Query

from secondme.application.common.interfaces import IGoogleAppCredentials


@dataclass(slots=True)
class GetGoogleAppQuery(Query):
    pass


class GetGoogleAppHandler:
    def __init__(self, google_app: IGoogleAppCredentials):
        self._google_app = google_app

    async def handle(self, query: GetGoogleAppQuery) -> dict:
        app = self._google_app.get()
        if app is None:
            return {"configured": False, "source": "", "client_id": ""}
        return {"configured": True, "source": app["source"], "client_id": app["client_id"]}
