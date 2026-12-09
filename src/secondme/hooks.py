"""Claude Code hooks (optional, installed from the Integrations page).

    python -m secondme.hooks session-start   # SessionStart: prints the project's memory briefing,
                                              # which Claude Code adds to the session context
    python -m secondme.hooks prompt           # UserPromptSubmit: logs the prompt as work history

They call your SecondMe server (local or remote) with the token from
`secondme-client login`. Claude Code sends the event as JSON on stdin.
A hook must never break the session: every error is swallowed and exit code is 0.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def session_start(event: dict, api) -> str:
    project = Path(event.get("cwd") or ".").name
    markdown = api.get("/memories/context", project=project)["markdown"]
    api.post("/activity", {"kind": "session_start", "subject": project, "detail": {"project": project, "source": "hook"}})
    return markdown[:4000]


def prompt(event: dict, api) -> str:
    text = (event.get("prompt") or "").strip()
    if text:
        project = Path(event.get("cwd") or ".").name
        api.post("/activity", {"kind": "prompt", "subject": text[:500], "detail": {"project": project, "source": "hook"}})
    return ""


def main(argv: list[str] | None = None, api=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        raw = sys.stdin.buffer.read().decode("utf-8", errors="replace") if not sys.stdin.isatty() else ""
        event = json.loads(raw) if raw.strip() else {}
        handler = {"session-start": session_start, "prompt": prompt}.get(argv[0] if argv else "")
        if handler:
            if api is None:
                from secondme.client import ApiClient, ClientConfig
                from secondme.infrastructure.services import background

                config = ClientConfig.load()
                if not config.ready:
                    return 0  # not signed in: stay silent
                # SecondMe on this computer not open? Start it in the background. Session start waits
                # for it (the briefing matters); other hooks only kick it off and stay fast.
                if not background.is_running(config.server):
                    background.ensure_running(config.server, wait=20 if handler is session_start else 0)
                api = ApiClient(config, timeout=8)
            output = handler(event, api)
            if output:
                # Always UTF-8 (Windows consoles default to a legacy code page).
                sys.stdout.buffer.write(output.encode("utf-8"))
                sys.stdout.flush()
    except Exception as exc:  # never break the user's session
        sys.stderr.write(f"secondme hook error: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
