"""Application settings loaded from environment variables and `.env`.

Powered by pydantic-settings: every field can be overridden with an
environment variable of the same name.

SecondMe is a local, single-user app: everything it stores (database,
runtime settings, logs) lives in one data directory — `SECONDME_HOME`,
default `~/.secondme`.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Application ---
    APP_NAME: str = "SecondMe"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False
    # Local app: listen on loopback only (it stores your API keys and can fetch URLs).
    HOST: str = "127.0.0.1"
    PORT: int = 8765
    API_PREFIX: str = "/api/v1"
    LOG_LEVEL: str = "INFO"
    CORS_ORIGINS: str = "http://127.0.0.1:8765,http://localhost:8765"
    RATE_LIMIT_RPM: int = 1200

    # --- Storage ---
    SECONDME_HOME: str = str(Path.home() / ".secondme")
    # Empty -> SQLite file inside SECONDME_HOME.
    DATABASE_URL: str = ""

    # --- OpenTelemetry tracing ---
    ENABLE_TRACING: bool = False
    OTLP_ENDPOINT: str = "http://jaeger:4317"

    # --- AI defaults (first run only; afterwards edit them in the Settings page) ---
    # none (offline mode) | anthropic (Claude) | openai (OpenAI or any compatible server: Ollama, vLLM...)
    AI_PROVIDER: str = "none"
    AI_MODEL: str = "claude-opus-5-5"
    AI_API_KEY: str = ""
    AI_BASE_URL: str = ""
    AI_MAX_ITERATIONS: int = 8

    # --- Web fetching ---
    FETCH_TIMEOUT_SECONDS: float = 12.0
    # Allow fetching private/loopback addresses (SSRF). Default: allowed locally, blocked on a server.
    ALLOW_PRIVATE_FETCH: bool | None = None

    # --- Multi-user server ---
    # local  = desktop app on your PC (workers may write to folders on this machine)
    # server = shared server (Docker/Kubernetes): integrations touching the server's disk are disabled
    DEPLOYMENT: str = "local"
    # Signs sessions and encrypts provider API keys. REQUIRED on a server; locally it is
    # generated once into SECONDME_HOME/secret.key.
    SECRET_KEY: str = ""
    # Anyone may create an account (the very first user always can and becomes admin).
    ALLOW_SIGNUP: bool = False
    SESSION_DAYS: int = 30
    # Job queue: empty = in-process (desktop); redis://... on a server (shared by all app replicas)
    REDIS_URL: str = ""
    # Background job consumers per app process
    JOB_WORKERS: int = 2
    # Optional: GitHub token for skill discovery (code search + higher rate limits)
    GITHUB_TOKEN: str = ""

    # --- Connectors (GitHub, Azure DevOps, Google, git) ---
    # On a server, connection base URLs must be on this list ("*." = any subdomain).
    CONNECTOR_ALLOWED_HOSTS: str = "api.github.com,github.com,dev.azure.com,*.visualstudio.com"
    # Transports git may use (GIT_ALLOW_PROTOCOL format, colon-separated).
    GIT_ALLOWED_PROTOCOLS: str = "https"
    # Public address users open (for OAuth redirect URIs behind a proxy), e.g. https://secondme.company.com
    PUBLIC_URL: str = ""
    # SecondMe's Google OAuth client (one for everyone: users then just "Sign in with Google").
    # Can also be set by an admin on the Connections page.
    GOOGLE_CLIENT_ID: str = ""
    # How long the system (accounts / sign-in) audit log is kept; workspaces set their own (default 3)
    AUDIT_SYSTEM_RETENTION_DAYS: int = 3
    # The brain may write and run Python on your files (code interpreter). Default: on for the desktop app,
    # off on a shared server (it runs as the server's user).
    CODE_RUNNER_ENABLED: bool | None = None
    CODE_TIMEOUT_SECONDS: int = 120
    # Desktop: how often the background service reads this computer's location (Windows Location, else IP).
    # 0 = off. A shared server never reads it: there each user's app window reports its own position.
    LOCATION_REFRESH_MINUTES: int = 15
    # Where a team writes its files when no project folder is given (one subfolder per team).
    # Empty = "SecondMe Projects" in your user folder. Not used on a shared server.
    PROJECTS_DIR: str = ""
    # VS Code coding chat: compact (summarize) the conversation above about this many tokens
    CODE_COMPACT_TOKENS: int = 60000
    CODE_MAX_STEPS: int = 150  # tool steps the VS Code agent may take for one message before it reports back

    @property
    def code_runner_enabled(self) -> bool:
        return (not self.is_server) if self.CODE_RUNNER_ENABLED is None else self.CODE_RUNNER_ENABLED
    GOOGLE_CLIENT_SECRET: str = ""
    # SecondMe's Microsoft 365 app (Outlook, Calendar, OneDrive): Entra ID app registration. Secret optional.
    MICROSOFT_CLIENT_ID: str = ""
    MICROSOFT_CLIENT_SECRET: str = ""
    MICROSOFT_TENANT: str = ""  # "" = common (work + personal accounts); or your tenant id / domain

    @property
    def connector_allowed_hosts(self) -> list[str]:
        return [h.strip() for h in self.CONNECTOR_ALLOWED_HOSTS.split(",") if h.strip()]

    @property
    def home_dir(self) -> Path:
        path = Path(self.SECONDME_HOME).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def database_url(self) -> str:
        return self.DATABASE_URL or f"sqlite:///{(self.home_dir / 'secondme.db').as_posix()}"

    @property
    def log_dir(self) -> str:
        return str(self.home_dir / "logs")

    @property
    def runtime_settings_path(self) -> Path:
        return self.home_dir / "settings.json"

    @property
    def is_server(self) -> bool:
        return self.DEPLOYMENT.strip().lower() == "server"

    @property
    def allow_private_fetch(self) -> bool:
        return (not self.is_server) if self.ALLOW_PRIVATE_FETCH is None else self.ALLOW_PRIVATE_FETCH

    @property
    def secret_key(self) -> str:
        if self.SECRET_KEY:
            return self.SECRET_KEY
        path = self.home_dir / "secret.key"
        if not path.exists():
            import secrets

            path.write_text(secrets.token_urlsafe(48), encoding="utf-8")
            try:
                path.chmod(0o600)
            except OSError:
                pass
        return path.read_text(encoding="utf-8").strip()

    @property
    def cors_origins(self) -> list[str]:
        """CORS_ORIGINS parsed into the list shape FastAPI expects."""
        if self.CORS_ORIGINS.strip() == "*":
            return ["*"]
        return [item.strip() for item in self.CORS_ORIGINS.split(",") if item.strip()]


settings = Settings()
