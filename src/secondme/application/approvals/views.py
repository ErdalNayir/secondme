"""What a person sees before approving an action."""

from secondme.application.common.views import to_view


def approval_view(job) -> dict:
    data = to_view(job, exclude=("events", "result"))
    payload = dict(job.payload or {})
    payload.pop("connection", None)
    data["payload"] = payload
    return data
