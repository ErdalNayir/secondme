"""OpenAI-compatible embeddings (OpenAI, vLLM, Ollama, LM Studio, gateways) per workspace."""

from __future__ import annotations

import threading

from secondme.application.common.interfaces import IEmbedder, ISettingsStore


class OpenAICompatibleEmbedder(IEmbedder):
    def __init__(self, store: ISettingsStore):
        self._store = store
        self._lock = threading.Lock()
        self._clients: dict[tuple, object] = {}

    def _config(self) -> tuple[dict | None, str]:
        settings = self._store.get()
        pid = settings.get("embedding_provider_id") or ""
        provider = next((p for p in settings["providers"] if p["id"] == pid), None)
        return provider, (settings.get("embedding_model") or "").strip()

    def available(self) -> bool:
        provider, model = self._config()
        return bool(provider and model and provider["type"] == "openai")

    def model_name(self) -> str:
        return self._config()[1]

    async def embed(self, texts: list[str]) -> list[list[float]]:
        provider, model = self._config()
        if not (provider and model):
            raise RuntimeError("No embedding model configured")
        key = (provider["id"], provider.get("base_url"), provider.get("api_key"), provider.get("tls_mode"),
               provider.get("ca_pem"))
        with self._lock:
            client = self._clients.get(key)
            if client is None:
                import openai

                from secondme.infrastructure.services.tls import verify_for

                tls = {"mode": provider.get("tls_mode") or "system", "ca_pem": provider.get("ca_pem") or ""}
                client = openai.AsyncOpenAI(api_key=provider.get("api_key") or "local", base_url=provider.get("base_url") or None,
                                            http_client=openai.DefaultAsyncHttpxClient(verify=verify_for(tls)))
                self._clients[key] = client
        response = await client.embeddings.create(model=model, input=texts)
        return [list(item.embedding) for item in response.data]
