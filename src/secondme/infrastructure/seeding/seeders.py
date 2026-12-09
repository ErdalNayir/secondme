"""Database seeders (`python scripts/manage_db.py seed`).

`demo_resources` adds a handful of well-known AI/dev tools so search, the
knowledge map and the agents have something to work with. Idempotent.
"""

from uuid import uuid4

from corewishlib.utils import utc_now_naive

from secondme.application.common.scope import current_scope
from secondme.infrastructure.database.models import ResourceModel

DEMO_RESOURCES = [
    ("LangGraph", "https://github.com/langchain-ai/langgraph",
     "Library for building stateful, multi-agent LLM workflows as graphs.", ["agents", "llm", "python"], "library"),
    ("Ollama", "https://ollama.com", "Run open LLMs (Llama, Mistral, Qwen) locally with an OpenAI-compatible API.",
     ["llm", "local", "ollama"], "ai-tool"),
    ("Docling", "https://github.com/docling-project/docling",
     "Converts PDFs, DOCX and slides into clean Markdown/JSON for RAG pipelines.", ["rag", "pdf", "python"], "library"),
    ("Qdrant", "https://qdrant.tech", "Open-source vector database for semantic search and RAG.",
     ["vector-db", "rag", "database"], "service"),
    ("n8n", "https://n8n.io", "Self-hostable workflow automation with AI agent nodes.",
     ["automation", "agents", "workflow"], "ai-tool"),
    ("FastAPI", "https://fastapi.tiangolo.com", "Modern, fast Python web framework for building APIs.",
     ["python", "api", "fastapi"], "library"),
    ("pywebview", "https://pywebview.flowrl.com", "Build desktop GUIs for Python apps with HTML/JS.",
     ["python", "desktop", "frontend"], "library"),
]


def seed_demo_resources(session, settings) -> None:
    scope = current_scope()
    for title, url, summary, tags, category in DEMO_RESOURCES:
        if session.query(ResourceModel).filter(ResourceModel.url == url,
                                               ResourceModel.workspace_id == scope.workspace_id).count():
            continue
        session.add(ResourceModel(
            id=str(uuid4()), kind="url", title=title, url=url, summary=summary, content=summary,
            tags=tags, category=category, source="seed", open_count=0, created_at=utc_now_naive(),
            last_opened_at=None, workspace_id=scope.workspace_id, created_by=scope.user_id,
        ))
