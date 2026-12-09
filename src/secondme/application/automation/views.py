"""API shapes for automation entities."""

from secondme.application.common.views import to_view


def watch_view(watch) -> dict:
    data = to_view(watch, exclude=("seen_ids",))
    data["seen"] = len(watch.seen_ids)
    return data


def custom_tool_view(tool) -> dict:
    data = to_view(tool, exclude=("secret_enc",))
    data["has_secret"] = bool(tool.secret_enc)
    return data
