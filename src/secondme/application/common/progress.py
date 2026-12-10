"""Live progress: code deep inside a run (team steps, eval cases...) reports what it is
doing without knowing about jobs. The job executor installs a sink; outside a job
`emit()` is a no-op."""

from __future__ import annotations

from collections.abc import Callable
from contextvars import ContextVar

_sink: ContextVar[Callable[[dict], None] | None] = ContextVar("secondme_progress", default=None)


class Cancelled(Exception):
    """Raised by emit() when the job was cancelled by the user."""


def emit(kind: str, message: str = "", **data) -> None:
    sink = _sink.get()
    if sink is not None:
        sink({"kind": kind, "message": message, **data})


def has_sink() -> bool:
    """True when someone listens to emit() (a job, or a live stream to the person)."""
    return _sink.get() is not None


def set_sink(sink: Callable[[dict], None] | None):
    return _sink.set(sink)


def reset_sink(token) -> None:
    _sink.reset(token)


_streaming: ContextVar[bool] = ContextVar("secondme_stream_tokens", default=False)


def is_streaming() -> bool:
    """True while the brain's own answer is being written to a person (stream its text)."""
    return _streaming.get() and _sink.get() is not None


class streaming:  # noqa: N801 - used as a context manager: `with progress.streaming(True): ...`
    """Turn text streaming on (the chat's answer) or off (nested agents, checks) for a block."""

    def __init__(self, on: bool = True):
        self._on = on
        self._token = None

    def __enter__(self):
        self._token = _streaming.set(self._on)
        return self

    def __exit__(self, *exc):
        _streaming.reset(self._token)
        return False
