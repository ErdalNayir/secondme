"""Entity -> JSON-ready dict (the API response shape)."""

from dataclasses import asdict
from datetime import datetime

from secondme.domain.entities import Resource


def to_view(entity, exclude: tuple[str, ...] = ()) -> dict:
    data = asdict(entity)
    for key in exclude:
        data.pop(key, None)
    for key, value in data.items():
        if isinstance(value, datetime):
            data[key] = value.isoformat() + "Z"
    return data


def resource_view(resource: Resource, score: float | None = None) -> dict:
    data = to_view(resource, exclude=("content",))
    data["has_content"] = bool(resource.content)
    if score is not None:
        data["score"] = round(score, 2)
    return data
