"""Small text utilities: URL extraction, keyword tagging, JSON parsing.

The heuristic tagger is what SecondMe uses in offline mode (and as a fallback
when the LLM answer cannot be parsed).
"""

import json
import re
from collections import Counter
from urllib.parse import urlparse

URL_PATTERN = re.compile(r"https?://[^\s<>\"')\]]+", re.IGNORECASE)
_WORD = re.compile(r"[a-zA-Z][a-zA-Z0-9+#.\-]{1,30}")

# keyword -> tag. Extend freely: this is the offline "brain" vocabulary.
KEYWORD_TAGS = {
    "llm": "llm", "gpt": "llm", "claude": "llm", "anthropic": "llm", "openai": "llm", "ollama": "llm",
    "mistral": "llm", "gemini": "llm", "llama": "llm",
    "agent": "agents", "agents": "agents", "agentic": "agents", "multi-agent": "agents", "crewai": "agents",
    "autogen": "agents", "langgraph": "agents",
    "rag": "rag", "retrieval": "rag", "embedding": "rag", "embeddings": "rag", "vector": "vector-db",
    "milvus": "vector-db", "weaviate": "vector-db", "qdrant": "vector-db", "chroma": "vector-db", "pinecone": "vector-db",
    "prompt": "prompting", "prompts": "prompting",
    "python": "python", "fastapi": "python", "django": "python", "pandas": "python", "pip": "python",
    "javascript": "javascript", "typescript": "javascript", "react": "frontend", "vue": "frontend", "svelte": "frontend",
    "css": "frontend", "tailwind": "frontend", "ui": "frontend",
    "docker": "devops", "kubernetes": "devops", "k8s": "devops", "helm": "devops", "terraform": "devops", "ci": "devops",
    "sql": "database", "postgres": "database", "postgresql": "database", "sqlite": "database", "mongodb": "database",
    "redis": "database",
    "dataset": "data", "datasets": "data", "analytics": "data", "etl": "data", "spark": "data",
    "image": "image-gen", "diffusion": "image-gen", "midjourney": "image-gen",
    "video": "video", "youtube": "video", "audio": "audio", "speech": "audio", "whisper": "audio", "tts": "audio",
    "automation": "automation", "workflow": "automation", "n8n": "automation", "zapier": "automation",
    "mcp": "mcp", "api": "api", "sdk": "api", "library": "library", "framework": "library",
    "tutorial": "learning", "course": "learning", "guide": "learning", "paper": "research", "arxiv": "research",
    "security": "security", "auth": "security", "test": "testing", "testing": "testing", "pytest": "testing",
    "productivity": "productivity", "notes": "productivity", "obsidian": "productivity", "notion": "productivity",
}

DOMAIN_CATEGORIES = {
    "github.com": "repo", "gitlab.com": "repo", "pypi.org": "library", "npmjs.com": "library",
    "huggingface.co": "model", "arxiv.org": "paper", "youtube.com": "video", "youtu.be": "video",
    "medium.com": "article", "dev.to": "article", "substack.com": "article", "docs.": "docs",
    "readthedocs.io": "docs", "producthunt.com": "ai-tool", "x.com": "post", "twitter.com": "post",
    "reddit.com": "discussion", "news.ycombinator.com": "discussion", "stackoverflow.com": "discussion",
}

_STOP = set(
    "the a an and or for with from that this your you are was were have has into about over more most "
    "use using used how what why when where which who will can not all any its our out get new best free "
    "app apps tool tools com www http https html page home docs".split()
)
# Words ignored by search queries ("recommend a tool for agents" -> "agents").
SEARCH_STOP = _STOP | set(
    "me my i is it to of in on do did does saved save find recommend suggest something thing things "
    "library libraries any some good please show give list want need".split()
)


def extract_urls(text: str) -> list[str]:
    """All http(s) URLs in *text*, trailing punctuation trimmed, order kept, deduplicated."""
    seen: list[str] = []
    for match in URL_PATTERN.findall(text or ""):
        url = match.rstrip(".,;:!?")
        if url not in seen:
            seen.append(url)
    return seen


def domain_of(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def tokenize(text: str) -> list[str]:
    return [word.lower().strip(".-") for word in _WORD.findall(text or "")]


def heuristic_tags(*texts: str, url: str = "", limit: int = 6) -> list[str]:
    """Tags from the keyword vocabulary, then frequent words, then the domain."""
    words = tokenize(" ".join(texts))
    tags: list[str] = []
    for word in words:
        tag = KEYWORD_TAGS.get(word)
        if tag and tag not in tags:
            tags.append(tag)
    if len(tags) < 3:
        counts = Counter(w for w in words if len(w) > 3 and w not in _STOP and w not in KEYWORD_TAGS)
        for word, _ in counts.most_common(3):
            if word not in tags:
                tags.append(word)
    host = domain_of(url) if url else ""
    if host:
        site = host.split(".")[-2] if host.count(".") >= 1 else host
        if site and site not in tags and site not in ("co", "com"):
            tags.append(site)
    return tags[:limit]


def guess_category(url: str, text: str = "") -> str:
    host = domain_of(url) if url else ""
    for key, category in DOMAIN_CATEGORIES.items():
        if key in host:
            return category
    lowered = (text or "").lower()
    if any(word in lowered for word in ("pip install", "npm install", "library", "sdk", "framework")):
        return "library"
    if any(word in lowered for word in (" ai ", "llm", "gpt", "assistant", "agent")):
        return "ai-tool"
    return "article" if url else "note"


def truncate(text: str, limit: int) -> str:
    text = (text or "").strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def first_sentences(text: str, limit: int = 280) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return truncate(text, limit)


def parse_json_block(text: str):
    """Parse the first JSON object/array in an LLM answer (tolerates ``` fences and prose)."""
    if not text:
        return None
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    candidate = fenced.group(1) if fenced else text
    for opener, closer in (("{", "}"), ("[", "]")):
        start, end = candidate.find(opener), candidate.rfind(closer)
        if start != -1 and end > start:
            try:
                return json.loads(candidate[start : end + 1])
            except json.JSONDecodeError:
                continue
    return None


def normalize_tags(tags) -> list[str]:
    result: list[str] = []
    for tag in tags or []:
        clean = re.sub(r"[^a-z0-9+#.\-]+", "-", str(tag).strip().lower()).strip("-")
        if clean and clean not in result:
            result.append(clean)
    return result[:10]


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")[:40] or "agent"
