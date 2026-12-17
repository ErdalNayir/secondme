"""Application-layer service contracts (ports).

The interface lives here, the concrete implementation lives in
infrastructure/services, and the container decides which one to inject.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from corewishlib.ai import ChatModel


@dataclass(slots=True)
class PageInfo:
    """What a web fetch learned about a URL."""

    url: str
    title: str = ""
    description: str = ""
    text: str = ""
    ok: bool = True
    error: str = ""


class IWebFetcher(ABC):
    """Reads a web page (title, description, visible text)."""

    @abstractmethod
    async def fetch(self, url: str) -> PageInfo:
        """Never raises: failures come back as PageInfo(ok=False, error=...)."""


class ISettingsStore(ABC):
    """Runtime settings the user edits in the UI.

    Shape: {"providers": [{id, name, type, model, api_key, base_url}],
            "default_provider_id": str, "enrich_provider_id": str, "ai_max_iterations": int}
    An empty default_provider_id means offline mode.
    """

    @abstractmethod
    def get(self) -> dict:
        """Current settings (secrets included — never return this to the UI as-is)."""

    @abstractmethod
    def update(self, changes: dict) -> dict:
        """Merge scalar settings, persist and return the new settings."""

    @abstractmethod
    def upsert_provider(self, provider: dict) -> dict:
        """Add (no id) or update a provider; returns the stored provider."""

    @abstractmethod
    def delete_provider(self, provider_id: str) -> None:
        """Remove a provider (defaults pointing to it are cleared)."""


class IModelProvider(ABC):
    """Hands out ChatModels — one per configured provider.

    No provider (or an unknown id) gives the offline model, so every
    feature still works (with rule-based answers) without an API key.
    """

    @abstractmethod
    def get_model(self, provider_id: str | None = None) -> ChatModel:
        """The model of *provider_id* ("" / None = the default provider)."""

    @abstractmethod
    def online(self, provider_id: str | None = None) -> bool:
        """True when that provider resolves to a real LLM."""

    @property
    @abstractmethod
    def is_online(self) -> bool:
        """True when the default provider is a real LLM."""

    @property
    @abstractmethod
    def enrich_provider_id(self) -> str:
        """Provider for cheap background work (summaries/tags); "" = default."""

    @property
    @abstractmethod
    def max_iterations(self) -> int:
        """Upper bound on model calls per agent run."""

    @abstractmethod
    def provider_config(self, provider_id: str) -> dict | None:
        """Raw provider settings (model, base_url, api_key...) — for workers that launch external tools."""

    @abstractmethod
    def label(self, provider_id: str | None = None) -> str:
        """Short display name of the model a provider id resolves to, e.g. "Claude · claude-opus-5-5"."""

    @abstractmethod
    def describe(self) -> dict:
        """Default provider/model/status plus every provider's status, for display."""

    @abstractmethod
    async def test(self, provider_id: str) -> dict:
        """Send a tiny request; returns {"ok": bool, "reply"|"error": str}."""


class IEmbedder(ABC):
    """Turns text into vectors (workspace's embedding model)."""

    @abstractmethod
    def available(self) -> bool: ...

    @abstractmethod
    def model_name(self) -> str: ...

    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class IImageGenerator(ABC):
    """Creates pictures from a text prompt (an OpenAI-compatible image model picked in Settings)."""

    @abstractmethod
    def available(self) -> bool:
        """True when an image model is set."""

    @abstractmethod
    async def generate(self, prompt: str, size: str = "1024x1024") -> bytes:
        """The picture (PNG / JPEG bytes). Raises RuntimeError with a readable message when it fails."""


class IWebSearch(ABC):
    """Web search (DuckDuckGo / SearXNG / Tavily / Brave)."""

    @abstractmethod
    def available(self) -> bool: ...

    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
    async def search(self, query: str, limit: int = 6) -> list[dict]:
        """[{title, url, snippet}]"""

    @abstractmethod
    async def search_images(self, query: str, limit: int = 6) -> list[dict]:
        """[{title, image, thumbnail, source}]: image = the picture's URL, source = the page it is on."""


class ISkillSource(ABC):
    """Finds and downloads skills (SKILL.md) on the web."""

    @abstractmethod
    async def search(self, query: str, limit: int = 8) -> list[dict]: ...

    @abstractmethod
    async def from_url(self, url: str) -> dict: ...


class IJobQueue(ABC):
    """Hands job ids to executors (in-process locally, Redis on a server)."""

    @abstractmethod
    async def push(self, job_id: str) -> None: ...

    @abstractmethod
    async def pop(self, timeout: float) -> str | None: ...


@dataclass(slots=True)
class WorkerResult:
    """Outcome of a worker run on a project folder."""

    ok: bool
    output: str
    files: list[str] = field(default_factory=list)  # "+ new.py", "~ changed.py", "- deleted.py"
    label: str = ""  # which tool/model did the work


class IWorkerRunner(ABC):
    """Runs a worker agent (coder / claude-code / cli) inside a project folder."""

    @abstractmethod
    async def run(self, profile, instruction: str, workdir: str) -> WorkerResult:
        """Never raises: failures come back as WorkerResult(ok=False)."""

    @abstractmethod
    def label(self, profile) -> str:
        """Display name of the tool + model a worker uses."""

    @abstractmethod
    def default_workdir(self, name: str) -> str:
        """Folder a team writes to when none was given (~/SecondMe Projects/<name>); "" on a shared server."""

    @abstractmethod
    def folder_tools(self, workdir: str) -> list:
        """list_files / read_file / write_file / edit_file / search_files locked to the project folder: given to
        team members that are not workers, so they can write the code too (creates the folder if needed)."""

    @abstractmethod
    def snapshot(self, workdir: str) -> dict:
        """The folder's files (path -> mtime, size), to see what a step changed."""

    @abstractmethod
    def changed_files(self, before: dict, after: dict) -> list[str]:
        """"+ new", "~ edited", "- deleted" between two snapshots."""


class ILocationService(ABC):
    """Where the user is right now (for "near me", weather, local questions)."""

    @abstractmethod
    def current(self, user_id: str) -> dict | None:
        """{latitude, longitude, accuracy_m, city, district, region, country, address, source, updated_at} or None."""

    @abstractmethod
    async def report(self, user_id: str, latitude: float, longitude: float, accuracy: float | None = None) -> dict:
        """The user's window / browser reported the device's position."""

    @abstractmethod
    async def refresh(self) -> dict | None:
        """Read this computer's location now (None on a shared server)."""


class IHostRunner(ABC):
    """The desktop app running worker agents of a shared SecondMe server on this computer (no runner command)."""

    @abstractmethod
    def status(self) -> dict:
        """{available, connected, server, name, state: off|connecting|online|error, error}."""

    @abstractmethod
    async def connect(self, server: str, email: str = "", password: str = "", token: str = "") -> dict:
        """Sign in to the shared server (email + password, or an access token), keep it and start serving."""

    @abstractmethod
    def disconnect(self) -> dict:
        """Stop serving and forget the connection."""


class ICodeChatStore(ABC):
    """The VS Code extension's saved chats (session history) of the current workspace and user.

    A chat: {id, title, project, created_at, updated_at, messages: [wire messages]}.
    """

    @abstractmethod
    def list(self) -> list[dict]:
        """Newest first: [{id, title, project, updated_at}]."""

    @abstractmethod
    def get(self, conversation_id: str) -> dict | None:
        """The whole chat, or None."""

    @abstractmethod
    def save(self, chat: dict) -> None:
        """Create or replace the chat."""

    @abstractmethod
    def delete(self, conversation_id: str) -> bool:
        """False when there was no such chat."""


class IBackgroundService(ABC):
    """SecondMe running in the background on this computer (start at login, stop)."""

    available: bool  # False on a shared server: there is no "this computer"

    @abstractmethod
    def status(self) -> dict:
        """pid, port, whether this process is the background server, start-at-login state."""

    @abstractmethod
    def set_autostart(self, enabled: bool) -> dict:
        """Turn start-at-login on/off for the current OS user; returns the new status."""

    @abstractmethod
    def stop(self) -> bool:
        """Stop the background server process; False when this process isn't one."""


class ICertificateInspector(ABC):
    """Reads a server's TLS certificate without trusting it (to show and pin it)."""

    @abstractmethod
    async def fetch(self, url: str) -> dict:
        """{pem, subject, issuer, not_after, sha256, self_signed, trusted_by_system}; ValueError if unreachable."""


class IGoogleAppCredentials(ABC):
    """SecondMe's own Google OAuth client, set up once by an admin."""

    @abstractmethod
    def get(self) -> dict | None:
        """{client_id, client_secret, source: environment|settings} or None when not set up."""

    @abstractmethod
    def save(self, client_id: str, client_secret: str) -> None:
        """Store it (ValueError when it comes from the environment)."""

    @abstractmethod
    def clear(self) -> None:
        """Remove it (ValueError when it comes from the environment)."""


class IModelCatalog(ABC):
    """Asks a provider which models it serves (OpenAI-compatible GET /models)."""

    @abstractmethod
    async def list_models(self, provider_id: str) -> list[dict]:
        """[{id, embedding: bool}]; ValueError when the provider can't be reached."""


class ICodeRunner(ABC):
    """Per-person file folder + running Python in it (the brain's code interpreter)."""

    enabled: bool

    @abstractmethod
    def save(self, workspace_id: str, user_id: str, filename: str, data: bytes) -> dict:
        """Store an uploaded file; returns {name, size, kind, url}."""

    @abstractmethod
    def list(self, workspace_id: str, user_id: str) -> list[dict]:
        """The person's files, newest first."""

    @abstractmethod
    def path(self, workspace_id: str, user_id: str, name: str):
        """Path of one file (FileNotFoundError when missing / outside the folder)."""

    @abstractmethod
    def delete(self, workspace_id: str, user_id: str, name: str) -> None:
        """Remove one file."""

    @abstractmethod
    def read_text(self, workspace_id: str, user_id: str, name: str, limit: int = 20_000) -> dict:
        """Text of a document (PDF, Word, text, Excel preview)."""

    @abstractmethod
    async def run(self, code: str, workspace_id: str, user_id: str, args: dict | None = None) -> dict:
        """Run Python in the person's folder: {ok, stdout, stderr, timed_out, files[, result]}."""
