"""Request DTOs for the knowledge feature (validated by FastAPI, mapped to commands/queries)."""

from pydantic import BaseModel, Field


class SaveUrlDTO(BaseModel):
    url: str = Field(min_length=8, max_length=2000)
    note: str = ""
    tags: list[str] = []


class SaveNoteDTO(BaseModel):
    title: str = ""
    text: str = Field(min_length=1)
    tags: list[str] = []


class UpdateResourceDTO(BaseModel):
    title: str | None = None
    summary: str | None = None
    content: str | None = None
    tags: list[str] | None = None
    category: str | None = None
