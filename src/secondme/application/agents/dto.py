"""Request DTOs for the agents feature (validated by FastAPI, mapped to commands/queries)."""

from pydantic import BaseModel, Field


class AgentDTO(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    role: str = Field(min_length=1, max_length=500)
    system_prompt: str = ""
    skill_ids: list[str] = []
    tools: list[str] = []
    provider_id: str = ""
    worker: str = ""  # "" thinker | coder | claude-code | cli
    worker_config: dict = {}


class AgentUpdateDTO(BaseModel):
    name: str | None = None
    role: str | None = None
    system_prompt: str | None = None
    skill_ids: list[str] | None = None
    tools: list[str] | None = None
    provider_id: str | None = None
    worker: str | None = None
    worker_config: dict | None = None


class RunAgentDTO(BaseModel):
    prompt: str = Field(min_length=1)
    workdir: str = ""
