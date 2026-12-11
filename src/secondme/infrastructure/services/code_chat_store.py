"""FileCodeChatStore - the VS Code extension's chats as JSON files, so old sessions can be opened again.

<home>/code_chats/<workspace>/<user>/<conversation id>.json, plus index.json (id -> title, project, time)
so the history list doesn't read every chat. The folder comes from the request scope: a person only
ever sees their own chats.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from secondme.application.common.interfaces import ICodeChatStore
from secondme.application.common.scope import current_scope

VALID_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")  # also keeps ids from reaching outside the folder
MAX_LISTED = 200


class FileCodeChatStore(ICodeChatStore):
    def __init__(self, home_dir: str | Path):
        self._root = Path(home_dir) / "code_chats"

    def list(self) -> list[dict]:
        index = self._index()
        chats = [{"id": chat_id, **info} for chat_id, info in index.items()]
        chats.sort(key=lambda c: c.get("updated_at", ""), reverse=True)
        return chats[:MAX_LISTED]

    def get(self, conversation_id: str) -> dict | None:
        if not VALID_ID.match(conversation_id):
            return None
        try:
            return json.loads((self._folder() / f"{conversation_id}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def save(self, chat: dict) -> None:
        if not VALID_ID.match(chat["id"]):
            raise ValueError("Invalid conversation id")
        folder = self._folder()
        folder.mkdir(parents=True, exist_ok=True)
        _write(folder / f"{chat['id']}.json", chat)
        index = self._index()
        index[chat["id"]] = {"title": chat.get("title", ""), "project": chat.get("project", ""),
                             "updated_at": chat.get("updated_at", "")}
        _write(folder / "index.json", index)

    def delete(self, conversation_id: str) -> bool:
        if not VALID_ID.match(conversation_id):
            return False
        index = self._index()
        found = index.pop(conversation_id, None) is not None
        path = self._folder() / f"{conversation_id}.json"
        if path.exists():
            path.unlink()
            found = True
        if found:
            _write(self._folder() / "index.json", index)
        return found

    def _folder(self) -> Path:
        scope = current_scope()
        return self._root / _safe(scope.workspace_id) / _safe(scope.user_id)

    def _index(self) -> dict:
        try:
            return json.loads((self._folder() / "index.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}


def _safe(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(value)) or "_"


def _write(path: Path, data: dict) -> None:
    """Write through a temporary file, so a crash never leaves half a chat."""
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, path)
