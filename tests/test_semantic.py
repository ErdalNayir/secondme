"""Meaning-based search: hybrid ranking, memory recall and background re-indexing.

A tiny deterministic "embedding model" maps words to concepts, so the test proves
that results are found by meaning, not by shared keywords.
"""

import time

import pytest

from conftest import API, data

CONCEPTS = {"pdf": 0, "document": 0, "documents": 0, "invoice": 0, "tables": 1, "spreadsheet": 1,
            "parsing": 2, "extract": 2, "read": 2, "deploy": 3, "kubernetes": 3, "helm": 3, "cluster": 3}


class ConceptEmbedder:
    def available(self):
        return True

    def model_name(self):
        return "concept-test"

    async def embed(self, texts):
        vectors = []
        for text in texts:
            vector = [0.0] * 5
            for word in text.lower().split():
                vector[CONCEPTS.get(word.strip(".,"), 4)] += 1.0 if word.strip(".,") in CONCEPTS else 0.05
            vectors.append(vector)
        return vectors


@pytest.fixture
def semantic(client):
    index = client.app.state.container.semantic
    original = index._embedder
    index._embedder = ConceptEmbedder()
    yield index
    index._embedder = original


def test_search_finds_by_meaning(client, semantic):
    note = data(client.post(f"{API}/resources/note", json={"title": "Invoice tool", "text": "extract tables from documents"}))
    hits = data(client.get(f"{API}/resources", params={"q": "pdf parsing"}))["items"]
    assert hits and hits[0]["id"] == note["id"]  # no shared keyword: found by meaning
    assert data(client.get(f"{API}/resources/semantic/status"))["available"] is True


def test_memory_recall_by_meaning(client, semantic):
    data(client.post(f"{API}/memories", json={"content": "We ship with helm onto the cluster", "project": "billing"}))
    found = data(client.get(f"{API}/memories", params={"q": "kubernetes deploy", "project": "billing"}))["items"]
    assert found and "helm" in found[0]["content"]


def test_reindex_job(client, semantic):
    job = data(client.post(f"{API}/resources/semantic/reindex"))
    deadline = time.time() + 20
    while time.time() < deadline:
        job = data(client.get(f"{API}/jobs/{job['id']}"))
        if job["status"] in ("done", "failed"):
            break
        time.sleep(0.2)
    assert job["status"] == "done", job
    assert job["result"]["total"] >= 2 and job["result"]["model"] == "concept-test"
