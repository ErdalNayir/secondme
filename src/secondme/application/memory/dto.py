"""Request DTOs for the memory feature (validated by FastAPI, mapped to commands/queries)."""

from pydantic import BaseModel, Field


class MemoryDTO(BaseModel):
    content: str = Field(min_length=1, max_length=20000)
    project: str = ""
    kind: str = "fact"
    title: str = ""
    tags: list[str] = []
    importance: int = Field(default=3, ge=1, le=5)
    source: str = Field(default="ui", max_length=32)
    external_id: str = Field(default="", max_length=1000)


class MemoryUpdateDTO(BaseModel):
    content: str | None = None
    project: str | None = None
    kind: str | None = None
    title: str | None = None
    tags: list[str] | None = None
    importance: int | None = Field(default=None, ge=1, le=5)
