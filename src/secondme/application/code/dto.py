"""Request DTOs for the code feature (validated by FastAPI, mapped to commands)."""

from pydantic import BaseModel, Field


class CodeChatDTO(BaseModel):
    message: str = Field(min_length=1, max_length=20000)
    conversation_id: str | None = None
    project: str = Field(default="", max_length=500)  # the editor's folder name: its memories are used
    context: str = Field(default="", max_length=60000)  # open file, selection, errors - sent by the editor


class ToolResultDTO(BaseModel):
    result: str = Field(default="", max_length=200000)
    is_error: bool = False  # True: the tool failed or the person rejected the change
