"""SecondMe's own Google OAuth client — registered ONCE by an admin, used by everyone.

Google only lets registered apps read Gmail / Drive, so somebody has to create an OAuth client in
Google Cloud. With it stored here, every user just clicks "Sign in with Google".

Where it comes from (first wins):
  * GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET environment variables (server, Kubernetes secret)
  * SECONDME_HOME/google_oauth.json, written from the Connections page by an admin (secret encrypted)

A "Desktop app" client needs no redirect URI registration: Google accepts any loopback
(http://127.0.0.1:<port>/...) redirect for it, which is what the desktop app uses.
"""

from __future__ import annotations

import json
from pathlib import Path

from secondme.infrastructure.security import decrypt_secret, encrypt_secret

_CONTEXT = "oauth:google-app"


class GoogleAppCredentials:
    def __init__(self, home_dir: Path, env_client_id: str = "", env_client_secret: str = ""):
        self._file = Path(home_dir) / "google_oauth.json"
        self._env = (env_client_id.strip(), env_client_secret.strip())

    def get(self) -> dict | None:
        if all(self._env):
            return {"client_id": self._env[0], "client_secret": self._env[1], "source": "environment"}
        try:
            data = json.loads(self._file.read_text(encoding="utf-8"))
            return {"client_id": data["client_id"], "client_secret": decrypt_secret(data["client_secret_enc"], _CONTEXT),
                    "source": "settings"}
        except (OSError, ValueError, KeyError):
            return None

    def save(self, client_id: str, client_secret: str) -> None:
        if all(self._env):
            raise ValueError("Google sign-in is set by the server's environment (GOOGLE_CLIENT_ID)")
        self._file.write_text(json.dumps({"client_id": client_id.strip(),
                                          "client_secret_enc": encrypt_secret(client_secret.strip(), _CONTEXT)}),
                              encoding="utf-8")
        try:
            self._file.chmod(0o600)
        except OSError:
            pass

    def clear(self) -> None:
        if all(self._env):
            raise ValueError("Google sign-in is set by the server's environment (GOOGLE_CLIENT_ID)")
        self._file.unlink(missing_ok=True)
