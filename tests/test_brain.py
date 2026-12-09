"""Brain: chat, skills, agents, the three team modes and the builder.

Runs on the offline model (no network). One test swaps in corewishlib's
ScriptedChatModel to check the real tool loop the way an LLM would drive it.
"""

import asyncio

from corewishlib.ai import ScriptedChatModel, ToolCall

from conftest import data
from secondme.application.common.scope import use_scope

API = "/api/v1"


def _by_name(client, kind: str) -> dict:
    return {item["name"]: item for item in data(client.get(f"{API}/{kind}"))["items"]}


def test_starter_kit_installed(client):
    assert {"Find the right tool", "Summarize URL", "Rediscover"} <= set(_by_name(client, "skills"))
    teams = _by_name(client, "teams")
    assert {t["mode"] for t in teams.values()} == {"sequential", "hierarchical", "cooperative"}


def test_chat_saves_urls_it_receives(client):
    answer = data(client.post(f"{API}/brain/chat", json={"message": "check this https://example.com/new-tool later"}))
    assert answer["tools_used"] == ["save_url"]
    assert "PdfMagic" in answer["answer"]


def test_chat_auto_runs_matching_skill(client):
    answer = data(client.post(f"{API}/brain/chat", json={"message": "recommend a library for pdf tables"}))
    assert answer["matched_skills"] == ["Find the right tool"]
    assert "run_skill" in answer["tools_used"]


def test_run_skill_directly(client):
    skill = _by_name(client, "skills")["Find the right tool"]
    result = data(client.post(f"{API}/skills/{skill['id']}/run", json={"input": "pdf"}))
    assert result["tools_used"] == ["search_knowledge"]


def test_team_modes(client):
    teams = _by_name(client, "teams")
    hierarchical = data(client.post(f"{API}/teams/{teams['Build Squad']['id']}/run", json={"task": "a pdf invoice parser"}))
    # 2 workers delegated + the supervisor's own step
    assert len(hierarchical["steps"]) == 3 and hierarchical["steps"][-1]["agent"].endswith("(supervisor)")

    sequential = data(client.post(f"{API}/teams/{teams['Research Pipeline']['id']}/run", json={"task": "rag app"}))
    assert [s["agent"] for s in sequential["steps"]] == ["Scout", "Architect", "Critic"]
    assert {s["model"] for s in sequential["steps"]} == {"offline"}  # each step says which model ran it

    cooperative = data(client.post(f"{API}/teams/{teams['Idea Jam']['id']}/run", json={"task": "side project"}))
    assert len(cooperative["steps"]) == 4  # 3 members x 1 round + synthesis

    runs = data(client.get(f"{API}/teams/runs"))["items"]
    assert len(runs) >= 3


def test_builder_plan_and_apply(client):
    blueprint = data(client.post(f"{API}/brain/build/plan", json={"description": "an app that tracks invoices from pdf"}))
    assert blueprint["generated_by"] == "template"
    assert blueprint["team"]["mode"] == "hierarchical" and len(blueprint["agents"]) == 4
    created = data(client.post(f"{API}/brain/build/apply", json={"blueprint": blueprint}))
    assert created["team"] and len(created["agents"]) == 4
    # applying twice never collides on names
    again = data(client.post(f"{API}/brain/build/apply", json={"blueprint": blueprint}))
    assert again["team"]["name"].endswith(" 2")


def test_tool_loop_with_scripted_llm(client, admin_scope):
    """The same runtime, driven by a scripted 'LLM' instead of the offline rules."""
    runtime = client.app.state.container.runtime

    class ScriptedProvider:
        is_online, max_iterations = True, 5

        def __init__(self, model):
            self.model = model

        def get_model(self, provider_id=None):
            return self.model

        def describe(self):
            return {"online": True}

        def label(self, provider_id=None):
            return "scripted"

    model = ScriptedChatModel([ToolCall(id="1", name="search_knowledge", arguments={"query": "pdf"}), "Use PdfMagic."])
    original = runtime._models
    runtime._models = ScriptedProvider(model)
    try:
        with use_scope(admin_scope):
            result = asyncio.run(runtime.chat("what do I have for pdf?"))
    finally:
        runtime._models = original
    assert result["answer"] == "Use PdfMagic." and result["tools_used"] == ["search_knowledge"]
    assert "PdfMagic" in model.calls[1][-1].content  # the tool result reached the model


def test_providers_keys_hidden_and_per_agent_model(client, admin_scope):
    saved = data(client.post(f"{API}/settings/providers", json={
        "name": "Local", "type": "openai", "model": "llama3.1", "base_url": "http://localhost:11434/v1",
        "api_key": "sk-secret-123456789"}))
    provider = saved["providers"][0]
    assert "api_key" not in provider and provider["api_key_set"] and provider["api_key_hint"] == "…6789"
    assert saved["default_provider_id"] == provider["id"]  # first provider becomes default
    assert saved["status"]["providers"][0]["online"] is True

    second = data(client.post(f"{API}/settings/providers", json={"name": "Claude", "type": "anthropic",
                                                                "model": "claude-opus-5-5", "api_key": "x" * 20}))
    claude_id = next(p["id"] for p in second["providers"] if p["name"] == "Claude")
    # empty key on update keeps the stored one
    kept = data(client.post(f"{API}/settings/providers", json={"id": claude_id, "type": "anthropic", "model": "claude-sonnet-5-5"}))
    assert next(p for p in kept["providers"] if p["id"] == claude_id)["api_key_set"] is True

    agent = data(client.post(f"{API}/agents", json={"name": "Local Tagger", "role": "a tagger", "provider_id": claude_id}))
    assert agent["provider_id"] == claude_id
    models = client.app.state.container.models
    with use_scope(admin_scope):
        assert type(models.get_model(claude_id)).__name__.endswith("AnthropicChatModel")
        assert type(models.get_model()).__name__.endswith("OpenAIChatModel")

    assert client.post(f"{API}/settings/providers", json={"type": "bogus", "model": "x"}).status_code == 400
    # back to offline for the other tests
    for p in kept["providers"]:
        data(client.delete(f"{API}/settings/providers/{p['id']}"))
    assert data(client.get(f"{API}/settings"))["status"]["online"] is False
