"""Request DTOs for the settings feature (validated by FastAPI, mapped to commands/queries)."""

from pydantic import BaseModel, Field


class SettingsDTO(BaseModel):
    default_provider_id: str | None = None
    enrich_provider_id: str | None = None
    ai_max_iterations: int | None = Field(default=None, ge=1, le=30)
    embedding_provider_id: str | None = None
    embedding_model: str | None = None
    image_provider_id: str | None = None  # OpenAI-compatible provider that creates pictures
    image_model: str | None = None  # e.g. gpt-image-1, dall-e-3, flux
    search_provider: str | None = None  # duckduckgo | searxng | tavily | brave | "" (off)
    search_url: str | None = None  # SearXNG base URL
    search_api_key: str | None = None  # Tavily / Brave key (stored encrypted)
    clear_search_api_key: bool = False
    verify_answers: bool | None = None  # double-check answers before showing them (slower, more correct)
    google_api_key: str | None = None  # YouTube search etc. (stored encrypted)
    clear_google_api_key: bool = False
    google_maps_api_key: str | None = None  # Places + Weather (stored encrypted)
    clear_google_maps_api_key: bool = False


class ProviderDTO(BaseModel):
    id: str | None = None
    name: str = ""
    type: str  # anthropic | openai (OpenAI-compatible: OpenAI, Ollama, LM Studio, vLLM...)
    model: str
    api_key: str = ""  # empty on update = keep the stored key
    base_url: str = ""
    clear_api_key: bool = False
    tls_mode: str | None = None  # system | custom | insecure
    ca_pem: str | None = None  # certificate to trust when tls_mode = custom


class CertificateFetchDTO(BaseModel):
    url: str = Field(min_length=8, max_length=500)
