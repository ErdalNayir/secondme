"""Request DTOs for the skills feature (validated by FastAPI, mapped to commands/queries)."""

from pydantic import BaseModel, Field


class SkillDTO(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    instructions: str = Field(min_length=1)
    triggers: list[str] = []
    tools: list[str] = []
    provider_id: str = ""
    source: str = ""


class SkillUpdateDTO(BaseModel):
    name: str | None = None
    description: str | None = None
    instructions: str | None = None
    triggers: list[str] | None = None
    tools: list[str] | None = None
    provider_id: str | None = None


class RunSkillDTO(BaseModel):
    input: str = ""


class DiscoverDTO(BaseModel):
    query: str = Field(min_length=2, max_length=300)


class UrlDTO(BaseModel):
    url: str = Field(min_length=8, max_length=2000)


class ApproveDTO(BaseModel):
    name: str = ""


class EvalCaseDTO(BaseModel):
    name: str = "Case"
    input: str = Field(min_length=1, max_length=20000)
    expectations: str = ""
    must_include: list[str] = []
    must_not_include: list[str] = []


class EvalRunDTO(BaseModel):
    provider_ids: list[str] = []
