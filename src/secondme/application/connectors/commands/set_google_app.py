"""Set-Google-app use case: an admin stores SecondMe's Google OAuth client once, so every user can
"Sign in with Google" without touching Google Cloud."""

from dataclasses import dataclass

from corewishlib.cqrs import Command
from corewishlib.exceptions import AuthorizationException, BusinessException

from secondme.application.common.interfaces import IGoogleAppCredentials
from secondme.application.common.scope import current_scope


@dataclass(slots=True)
class SetGoogleAppCommand(Command):
    client_id: str = ""
    client_secret: str = ""
    clear: bool = False


class SetGoogleAppHandler:
    def __init__(self, google_app: IGoogleAppCredentials):
        self._google_app = google_app

    async def handle(self, command: SetGoogleAppCommand) -> dict:
        if not current_scope().is_admin:
            raise AuthorizationException("Only an admin can set up Google sign-in")
        try:
            if command.clear:
                self._google_app.clear()
                return {"configured": False}
            client_id = command.client_id.strip()
            if not client_id.endswith(".apps.googleusercontent.com") or not command.client_secret.strip():
                raise BusinessException("Paste the OAuth client ID (…apps.googleusercontent.com) and its secret")
            self._google_app.save(client_id, command.client_secret)
        except ValueError as exc:
            raise BusinessException(str(exc)) from exc
        return {"configured": True, "client_id": client_id}
