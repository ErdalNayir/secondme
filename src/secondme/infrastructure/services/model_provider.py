"""ModelProvider — builds one corewishlib ChatModel per configured provider.

  anthropic -> corewishlib AnthropicChatModel (Claude)
  openai    -> corewishlib OpenAIChatModel (OpenAI, or Ollama / LM Studio / vLLM via base URL)
  none      -> OfflineChatModel (rule-based, no network)

Models are cached per provider and rebuilt when that provider's settings change.
"""

import asyncio
import threading

from loguru import logger

from corewishlib.ai import ChatModel, Message

from secondme.application.common.interfaces import IModelProvider, ISettingsStore
from secondme.infrastructure.services.offline_model import OfflineChatModel
from secondme.infrastructure.services.streaming_models import StreamingAnthropicChatModel, StreamingOpenAIChatModel
from secondme.infrastructure.services.tls import is_certificate_error, verify_for

_OFFLINE = OfflineChatModel()


class ModelProvider(IModelProvider):
    def __init__(self, store: ISettingsStore):
        self._store = store
        self._lock = threading.Lock()
        # provider id -> (settings fingerprint, model, error)
        self._cache: dict[str, tuple[tuple, ChatModel, str]] = {}

    def _resolve(self, provider_id: str | None) -> tuple[ChatModel, str]:
        config = self._store.get()
        pid = provider_id or config.get("default_provider_id") or ""
        provider = next((p for p in config.get("providers", []) if p["id"] == pid), None)
        if provider is None:
            return _OFFLINE, ""
        key = tuple(provider.get(k, "") for k in ("type", "model", "api_key", "base_url", "tls_mode", "ca_pem"))
        with self._lock:
            cached = self._cache.get(pid)
            if cached is None or cached[0] != key:
                model, error = _build(provider)
                cached = (key, model, error)
                self._cache[pid] = cached
            return cached[1], cached[2]

    def get_model(self, provider_id: str | None = None) -> ChatModel:
        return self._resolve(provider_id)[0]

    def online(self, provider_id: str | None = None) -> bool:
        return not isinstance(self.get_model(provider_id), OfflineChatModel)

    @property
    def is_online(self) -> bool:
        return self.online(None)

    @property
    def enrich_provider_id(self) -> str:
        return self._store.get().get("enrich_provider_id") or ""

    @property
    def max_iterations(self) -> int:
        return int(self._store.get().get("ai_max_iterations") or 8)

    def provider_config(self, provider_id: str) -> dict | None:
        return next((p for p in self._store.get().get("providers", []) if p["id"] == provider_id), None)

    def label(self, provider_id: str | None = None) -> str:
        config = self._store.get()
        pid = provider_id or config.get("default_provider_id") or ""
        provider = next((p for p in config.get("providers", []) if p["id"] == pid), None)
        if provider is None or not self.online(pid):
            return "offline"
        return f"{provider.get('name') or provider['type']} · {provider.get('model', '')}"

    def describe(self) -> dict:
        config = self._store.get()
        default_id = config.get("default_provider_id") or ""
        providers = []
        for provider in config.get("providers", []):
            model, error = self._resolve(provider["id"])
            providers.append({"id": provider["id"], "name": provider.get("name", ""), "type": provider["type"],
                              "model": provider.get("model", ""), "online": not isinstance(model, OfflineChatModel),
                              "error": error, "default": provider["id"] == default_id})
        default = next((p for p in providers if p["default"]), None)
        return {
            "provider": default["name"] if default else "none",
            "model": default["model"] if default and default["online"] else "offline",
            "online": bool(default and default["online"]),
            "error": default["error"] if default else "",
            "providers": providers,
        }

    async def test(self, provider_id: str) -> dict:
        model, error = self._resolve(provider_id)
        if isinstance(model, OfflineChatModel):
            return {"ok": False, "error": error or "Provider not found"}
        try:
            response = await asyncio.wait_for(
                model.complete([Message.user("Reply with exactly: OK")], system="You are a connectivity check."),
                timeout=60,
            )
            return {"ok": True, "reply": (response.message.content or "")[:200]}
        except Exception as exc:
            error = f"{type(exc).__name__}: {str(exc)[:400]}"
            if is_certificate_error(exc):
                error = ("The server's TLS certificate isn't trusted (self-signed or a private CA). Edit the provider "
                         "and under 'Certificate' choose 'Trust a specific certificate' > Fetch from server.")
            return {"ok": False, "error": error, "certificate": is_certificate_error(exc)}


def _build(provider: dict) -> tuple[ChatModel, str]:
    kind = provider.get("type")
    model_name = (provider.get("model") or "").strip()
    api_key = (provider.get("api_key") or "").strip() or None
    base_url = (provider.get("base_url") or "").strip() or None
    # TLS: the OS certificate store by default, or the provider's pinned certificate / no verification
    tls = {"mode": provider.get("tls_mode") or "system", "ca_pem": provider.get("ca_pem") or ""}
    try:
        if kind == "anthropic":
            import anthropic

            if base_url:  # Anthropic-compatible gateway (LiteLLM, vLLM's /v1/messages, ...)
                client = anthropic.AsyncAnthropic(api_key=api_key or "none", base_url=base_url,
                                                  http_client=anthropic.DefaultAsyncHttpxClient(verify=verify_for(tls)))
                return StreamingAnthropicChatModel(model_name or "claude-opus-5-5", client=client, refusal_fallback=False), ""
            # api_key None = the SDK reads ANTHROPIC_API_KEY
            client = anthropic.AsyncAnthropic(api_key=api_key,
                                              http_client=anthropic.DefaultAsyncHttpxClient(verify=verify_for(tls)))
            return StreamingAnthropicChatModel(model_name or "claude-opus-5-5", client=client), ""
        if kind == "openai":
            if not model_name:
                raise ValueError("Set a model name")
            import openai

            # Local servers (Ollama, LM Studio, vLLM) accept any key.
            client = openai.AsyncOpenAI(api_key=api_key or ("local" if base_url else None), base_url=base_url,
                                        http_client=openai.DefaultAsyncHttpxClient(verify=verify_for(tls)))
            return StreamingOpenAIChatModel(model_name, client=client), ""
        raise ValueError(f"Unknown provider type {kind!r}")
    except Exception as exc:
        logger.warning(f"Provider '{provider.get('name')}' could not be configured: {exc}")
        return _OFFLINE, f"{type(exc).__name__}: {exc}"


EMBEDDING_HINTS = ("embed", "bge", "e5-", "gte", "nomic", "minilm", "mxbai", "jina", "arctic-embed")


class ModelCatalog:
    """IModelCatalog adapter: OpenAI-compatible /models with the provider's key and TLS settings."""

    def __init__(self, store: ISettingsStore):
        self._store = store

    async def list_models(self, provider_id: str) -> list[dict]:
        import openai

        provider = next((p for p in self._store.get().get("providers", []) if p["id"] == provider_id), None)
        if provider is None:
            raise ValueError("Unknown provider")
        if provider.get("type") != "openai":
            raise ValueError("Only OpenAI-compatible providers can list their models")
        tls = {"mode": provider.get("tls_mode") or "system", "ca_pem": provider.get("ca_pem") or ""}
        client = openai.AsyncOpenAI(api_key=provider.get("api_key") or "local", base_url=provider.get("base_url") or None,
                                    http_client=openai.DefaultAsyncHttpxClient(verify=verify_for(tls)), max_retries=0,
                                    timeout=20)
        try:
            page = await client.models.list()
        except Exception as exc:
            raise ValueError(f"{type(exc).__name__}: {str(exc)[:300]}") from exc
        ids = sorted({m.id for m in page.data})
        return [{"id": i, "embedding": any(h in i.lower() for h in EMBEDDING_HINTS)} for i in ids]
