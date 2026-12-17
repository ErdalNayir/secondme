"""OpenAI-compatible image generation (OpenAI gpt-image / DALL-E, LiteLLM, LocalAI, ...) per workspace.

The provider and model are picked in Settings (image_provider_id, image_model). The picture comes back as
base64 (gpt-image) or as a URL (DALL-E, some gateways): both end up as bytes.
"""

from __future__ import annotations

import base64
import threading

from secondme.application.common.interfaces import IImageGenerator, ISettingsStore


class OpenAICompatibleImageGenerator(IImageGenerator):
    def __init__(self, store: ISettingsStore):
        self._store = store
        self._lock = threading.Lock()
        self._clients: dict[tuple, object] = {}

    def _config(self) -> tuple[dict | None, str]:
        settings = self._store.get()
        pid = settings.get("image_provider_id") or ""
        provider = next((p for p in settings["providers"] if p["id"] == pid), None)
        return provider, (settings.get("image_model") or "").strip()

    def available(self) -> bool:
        provider, model = self._config()
        return bool(provider and model and provider["type"] == "openai")

    async def generate(self, prompt: str, size: str = "1024x1024") -> bytes:
        import openai

        provider, model = self._config()
        if not (provider and model and provider["type"] == "openai"):
            raise RuntimeError("No image model is set: choose one in Settings > Image model")
        client = self._client(provider)
        try:
            try:
                response = await client.images.generate(model=model, prompt=prompt, size=size, n=1)
            except openai.BadRequestError:  # the model doesn't have this size: let it pick its own
                response = await client.images.generate(model=model, prompt=prompt, n=1)
        except openai.OpenAIError as exc:
            raise RuntimeError(f"The image model failed: {str(exc)[:400]}") from exc
        if not response.data:
            raise RuntimeError("The image model returned no picture")
        item = response.data[0]
        if item.b64_json:
            return base64.b64decode(item.b64_json)
        if item.url:  # download it with the provider's certificate settings
            import httpx

            from secondme.infrastructure.services.tls import verify_for

            async with httpx.AsyncClient(verify=verify_for(_tls(provider)), timeout=120) as http:
                result = await http.get(item.url)
                result.raise_for_status()
                return result.content
        raise RuntimeError("The image model returned no picture")

    def _client(self, provider: dict):
        key = (provider["id"], provider.get("base_url"), provider.get("api_key"), provider.get("tls_mode"),
               provider.get("ca_pem"))
        with self._lock:
            client = self._clients.get(key)
            if client is None:
                import openai

                from secondme.infrastructure.services.tls import verify_for

                client = openai.AsyncOpenAI(api_key=provider.get("api_key") or "local", base_url=provider.get("base_url") or None,
                                            http_client=openai.DefaultAsyncHttpxClient(verify=verify_for(_tls(provider))),
                                            timeout=300)
                self._clients[key] = client
            return client


def _tls(provider: dict) -> dict:
    return {"mode": provider.get("tls_mode") or "system", "ca_pem": provider.get("ca_pem") or ""}
