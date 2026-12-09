"""Claude Code / VS Code integration: config files, hooks, skills import/export (temp dirs only)."""

import json

import pytest

from conftest import data
from secondme.infrastructure.services.integrations import EXPORT_MARKER, IntegrationService

API = "/api/v1"


@pytest.fixture
def integrations(client, tmp_path):
    """Point the integration service at throwaway Claude/VS Code folders."""
    container = client.app.state.container
    original = container.integrations
    fake = IntegrationService(tmp_path / "home", claude_home=tmp_path / ".claude",
                              vscode_user_dir=tmp_path / "Code" / "User", claude_config=tmp_path / ".claude.json")
    for handler in container.mediator._handlers.values():
        if getattr(handler, "_integrations", None) is original:
            handler._integrations = fake
    yield fake
    for handler in container.mediator._handlers.values():
        if getattr(handler, "_integrations", None) is fake:
            handler._integrations = original


def test_vscode_and_hooks_config(client, integrations):
    settings_file = integrations.claude_home / "settings.json"
    settings_file.parent.mkdir(parents=True)
    settings_file.write_text(json.dumps({"model": "opus", "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "x"}]}]}}))

    data(client.post(f"{API}/integrations/vscode", json={"enabled": True}))
    vscode = json.loads(integrations.vscode_mcp_path.read_text())
    assert vscode["servers"]["secondme"]["args"] == ["-m", "secondme.mcp_server"]

    data(client.post(f"{API}/integrations/hooks", json={"enabled": True}))
    hooks = json.loads(settings_file.read_text())["hooks"]
    assert "secondme.hooks session-start" in json.dumps(hooks["SessionStart"])
    assert hooks["Stop"] and json.loads(settings_file.read_text())["model"] == "opus"  # user config kept
    assert (settings_file.parent / "settings.json.secondme-backup").exists()

    data(client.post(f"{API}/integrations/hooks", json={"enabled": False}))
    hooks = json.loads(settings_file.read_text())["hooks"]
    assert "SessionStart" not in hooks and hooks["Stop"]

    status = data(client.get(f"{API}/integrations"))
    assert status["vscode"]["mcp_registered"] is True and status["claude_code"]["hooks_installed"] is False


def test_unparseable_config_is_not_overwritten(client, integrations):
    integrations.vscode_mcp_path.parent.mkdir(parents=True)
    integrations.vscode_mcp_path.write_text('{ // comment\n "servers": {} }')
    assert client.post(f"{API}/integrations/vscode", json={"enabled": True}).status_code == 400
    assert "comment" in integrations.vscode_mcp_path.read_text()


def test_skills_import_and_export(client, integrations):
    skill_dir = integrations.skills_dir / "graphify"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text('---\nname: graphify\ndescription: "Build a knowledge graph"\n---\n# Steps\nDo it.')

    result = data(client.post(f"{API}/integrations/claude-code/skills/import"))
    assert result == {"imported": 1, "updated": 0, "skipped": 0}
    skills = {s["name"]: s for s in data(client.get(f"{API}/skills"))["items"]}
    assert skills["graphify"]["source"] == "claude-code"

    exported = data(client.post(f"{API}/integrations/claude-code/skills/{skills['Find the right tool']['id']}/export"))
    text = open(exported["path"], encoding="utf-8").read()
    assert EXPORT_MARKER in text and "name: find-the-right-tool" in text
    # exports are not re-imported as duplicates
    assert data(client.post(f"{API}/integrations/claude-code/skills/import"))["imported"] == 0
    # a Claude Code skill is never overwritten by an export
    assert client.post(f"{API}/integrations/claude-code/skills/{skills['graphify']['id']}/export").status_code == 400
