"""Request DTOs for the jobs feature (validated by FastAPI, mapped to commands/queries)."""

from pydantic import BaseModel, Field


class StartRunDTO(BaseModel):
    kind: str  # team_run | agent_run | skill_run
    target_id: str
    input: str = ""
    workdir: str = ""
    runner_id: str = ""


class RunnerDTO(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    platform: str = ""


class ResultDTO(BaseModel):
    ok: bool = True
    output: str = ""
    files: list[str] = []
    label: str = ""
    data: dict = {}


class CompleteDTO(BaseModel):
    provider_id: str = ""
    messages: list[dict]
    tools: list[dict] = []
    system: str | None = None
