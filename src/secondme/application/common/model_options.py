"""Per-request model options the caller picks (the VS Code extension's reasoning picker).

Set for a block with `with model_options.reasoning("high"): ...`; the streaming chat models read it.
Images travel on the user Message itself: `attach_images(message, images)`.
"""

from __future__ import annotations

import re
from contextvars import ContextVar

from corewishlib.ai import Message

# Reasoning levels from least to most thinking (providers name subsets of them: Claude low..max,
# OpenAI minimal..xhigh, Qwen off/low/high/xhigh).
EFFORTS = ("off", "minimal", "low", "medium", "high", "xhigh", "max")

_effort: ContextVar[str] = ContextVar("secondme_effort", default="")


def effort() -> str:
    """The reasoning effort picked for this request; "" = the provider's default."""
    return _effort.get()


class reasoning:  # noqa: N801 - used as a context manager: `with model_options.reasoning("high"): ...`
    def __init__(self, level: str):
        self._level = level if level in EFFORTS else ""
        self._token = None

    def __enter__(self):
        self._token = _effort.set(self._level)
        return self

    def __exit__(self, *exc):
        _effort.reset(self._token)
        return False


def closest(level: str, available: list[str] | None) -> str:
    """The available level nearest to *level* (a tie goes to the higher one)."""
    if not available or level in available:
        return level
    rank = EFFORTS.index(level)
    return min(available, key=lambda a: (abs(EFFORTS.index(a) - rank), -EFFORTS.index(a)))


def levels_in(error: str) -> list[str]:
    """Reasoning levels listed in a provider's error message ("must be one of ('xhigh', 'high', 'low', 'off')")."""
    found = [w for w in dict.fromkeys(re.findall(r"['\"`](\w+)['\"`]", error)) if w in EFFORTS]
    return found if len(found) >= 2 else []


def attach_images(message: Message, images: list[dict]) -> Message:
    """Images ({"media_type": "image/png", "data": <base64>}) sent with a user message."""
    if images:
        message.provider_data["images"] = [{"media_type": i["media_type"], "data": i["data"]} for i in images]
    return message


def images_of(message: Message) -> list[dict]:
    return message.provider_data.get("images") or [] if message.role == "user" else []


def image_type(data: bytes) -> tuple[str, str]:
    """(media type, file extension) of a picture, from its first bytes."""
    if data.startswith(b"\xff\xd8"):
        return "image/jpeg", ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", ".webp"
    if data.startswith(b"GIF8"):
        return "image/gif", ".gif"
    return "image/png", ".png"


def image_file_name(prompt: str, data: bytes) -> str:
    """A file name for a created picture, e.g. "image_red_fox_in_snow.png"."""
    name = re.sub(r"[^a-z0-9]+", "_", prompt.lower()).strip("_")[:40] or "picture"
    return f"image_{name}{image_type(data)[1]}"
