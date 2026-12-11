"""Request DTOs for the code feature (validated by FastAPI, mapped to commands)."""

from typing import Literal

from pydantic import BaseModel, Field


class ImageDTO(BaseModel):
    media_type: Literal["image/png", "image/jpeg", "image/gif", "image/webp"]
    data: str = Field(min_length=1, max_length=7_000_000)  # base64, about 5 MB of picture


class CodeChatDTO(BaseModel):
    message: str = Field(min_length=1, max_length=20000)
    conversation_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,64}$")  # saved under this name
    project: str = Field(default="", max_length=500)  # the editor's folder name: its memories are used
    context: str = Field(default="", max_length=60000)  # open file, selection, errors - sent by the editor
    mode: Literal["ask", "acceptEdits", "auto", "plan"] = "ask"  # plan: look only, then propose a plan
    effort: Literal["", "off", "low", "medium", "high", "xhigh", "max"] = ""  # how hard the model thinks; "" = its default
    images: list[ImageDTO] = Field(default_factory=list, max_length=5)  # screenshots pasted into the chat


class AddMessageDTO(BaseModel):
    message: str = Field(min_length=1, max_length=20000)  # sent while the chat is working


class ToolResultDTO(BaseModel):
    result: str = Field(default="", max_length=200000)
    is_error: bool = False  # True: the tool failed or the person rejected the change
