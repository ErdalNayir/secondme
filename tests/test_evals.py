"""Skill evals: cases, rule checks, LLM judge, multi-model comparison, history."""

import time

from corewishlib.ai import ChatResponse, Message

from conftest import API, data


def wait_job(client, job_id, timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = data(client.get(f"{API}/jobs/{job_id}"))
        if job["status"] in ("done", "failed", "cancelled"):
            return job
        time.sleep(0.2)
    raise AssertionError(job)


def _skill(client, name="Find the right tool"):
    return next(s for s in data(client.get(f"{API}/skills"))["items"] if s["name"] == name)


def test_rule_checks_offline(client):
    skill = _skill(client)
    drafted = data(client.post(f"{API}/skills/{skill['id']}/evals/generate"))["items"]
    assert len(drafted) == 1  # offline: one template case
    data(client.post(f"{API}/skills/{skill['id']}/evals/cases", json={
        "name": "mentions knowledge", "input": "pdf tools", "must_include": ["knowledge base"]}))
    data(client.post(f"{API}/skills/{skill['id']}/evals/cases", json={
        "name": "impossible", "input": "pdf tools", "must_include": ["zzz-never-said"]}))
    job = data(client.post(f"{API}/skills/{skill['id']}/evals/run", json={}))
    done = wait_job(client, job["id"])
    assert done["status"] == "done", done
    run = data(client.get(f"{API}/skills/{skill['id']}/evals"))["runs"][0]
    by_case = {r["case"]: r for r in run["results"]}
    assert by_case["mentions knowledge"]["passed"] and by_case["mentions knowledge"]["score"] == 10
    assert not by_case["impossible"]["passed"] and by_case["impossible"]["missing"] == ["zzz-never-said"]
    assert run["total"] == 3 and not by_case["impossible"]["judged"]


class Judge:
    """Skill answers depend on the 'model'; the judge always gives 8/10."""

    def __init__(self, answer):
        self.answer = answer

    async def complete(self, messages, tools=(), system=None):
        if system and "grade the output" in system:
            return ChatResponse(Message.assistant('{"score": 8, "pass": true, "reason": "Recommends a fitting tool"}'))
        return ChatResponse(Message.assistant(self.answer))


class TwoModels:
    is_online, max_iterations, enrich_provider_id = True, 3, ""

    def get_model(self, provider_id=None):
        return Judge("Use Camelot for PDF tables." if provider_id == "good" else "No idea.")

    def online(self, provider_id=None):
        return True

    def label(self, provider_id=None):
        return f"fake · {provider_id or 'default'}"

    def describe(self):
        return {"online": True}


def test_judge_and_model_comparison(client):
    container = client.app.state.container
    skill = data(client.post(f"{API}/skills", json={"name": "PDF picker", "description": "Pick a PDF library",
                                                    "instructions": "Recommend one library for {{input}}"}))
    data(client.post(f"{API}/skills/{skill['id']}/evals/cases", json={
        "name": "tables", "input": "tables", "expectations": "Names a concrete library", "must_include": ["camelot"]}))
    originals = (container.runtime._models, container.evals._models)
    container.runtime._models = container.evals._models = TwoModels()
    try:
        job = data(client.post(f"{API}/skills/{skill['id']}/evals/run", json={"provider_ids": ["good", "weak"]}))
        done = wait_job(client, job["id"])
    finally:
        container.runtime._models, container.evals._models = originals
    assert done["status"] == "done", done
    scores = {m["model"]: m["score"] for m in done["result"]["models"]}
    assert scores == {"fake · good": 8.0, "fake · weak": 4.0}  # missing "camelot" caps the judge at 4
    runs = data(client.get(f"{API}/skills/{skill['id']}/evals"))["runs"]
    assert {r["model_label"] for r in runs} == {"fake · good", "fake · weak"}
    assert next(r for r in runs if r["model_label"] == "fake · good")["results"][0]["judged"] is True
