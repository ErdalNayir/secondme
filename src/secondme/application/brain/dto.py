"""Request DTOs for the brain feature (validated by FastAPI, mapped to commands/queries)."""

from typing import Any

from pydantic import BaseModel, Field


class ChatDTO(BaseModel):
    message: str = Field(min_length=1, max_length=20000)
    conversation_id: str | None = None
    web: bool = False  # search the web first (the globe button in the chat box)


class DescribeDTO(BaseModel):
    description: str = Field(min_length=3, max_length=8000)


class BlueprintDTO(BaseModel):
    blueprint: dict[str, Any]
