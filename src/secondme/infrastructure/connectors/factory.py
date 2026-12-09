"""Builds connector clients and the GitRunner (one place to inject test transports)."""

from __future__ import annotations

import httpx

from secondme.infrastructure.connectors.clients import (
    AzureDevOpsClient,
    GitHubClient,
    GoogleApiClient,
    GoogleClient,
    google_auth_url,
    google_exchange,
)
from secondme.infrastructure.connectors.git import GitRunner
from secondme.infrastructure.connectors.microsoft import MicrosoftClient, microsoft_auth_url, microsoft_exchange


class ConnectorFactory:
    def __init__(self, git_protocols: str = "https", transport: httpx.AsyncBaseTransport | None = None):
        self.git_protocols = git_protocols
        self.transport = transport  # tests: httpx.MockTransport

    def github(self, token: str, base_url: str = "") -> GitHubClient:
        return GitHubClient(token, base_url, transport=self.transport)

    def azure_devops(self, org_url: str, token: str) -> AzureDevOpsClient:
        return AzureDevOpsClient(org_url, token, transport=self.transport)

    def google(self, client_id: str, client_secret: str, refresh_token: str) -> GoogleClient:
        return GoogleClient(client_id, client_secret, refresh_token, transport=self.transport)

    def google_auth_url(self, client_id: str, redirect_uri: str, state: str, challenge: str) -> str:
        return google_auth_url(client_id, redirect_uri, state, challenge)

    async def google_exchange(self, client_id, client_secret, code, redirect_uri, verifier) -> dict:
        return await google_exchange(client_id, client_secret, code, redirect_uri, verifier, transport=self.transport)

    def microsoft(self, client_id: str, client_secret: str, tenant: str, refresh_token: str, on_refresh=None) -> MicrosoftClient:
        return MicrosoftClient(client_id, client_secret, tenant, refresh_token, on_refresh, transport=self.transport)

    def microsoft_auth_url(self, client_id: str, tenant: str, redirect_uri: str, state: str, challenge: str) -> str:
        return microsoft_auth_url(client_id, tenant, redirect_uri, state, challenge)

    async def microsoft_exchange(self, client_id, client_secret, tenant, code, redirect_uri, verifier) -> dict:
        return await microsoft_exchange(client_id, client_secret, tenant, code, redirect_uri, verifier, transport=self.transport)

    def google_api(self, api_key: str, maps_key: str = "") -> GoogleApiClient:
        return GoogleApiClient(api_key, maps_key, transport=self.transport)

    def git(self) -> GitRunner:
        return GitRunner(self.git_protocols)


class Crypto:
    """Adapter over infrastructure.security for the application layer."""

    def encrypt(self, plaintext: str, context: str) -> str:
        from secondme.infrastructure.security import encrypt_secret

        return encrypt_secret(plaintext, context)

    def decrypt(self, token: str, context: str) -> str:
        from secondme.infrastructure.security import decrypt_secret

        return decrypt_secret(token, context)
