"""Paged lists: memories and library resources (page=0 keeps the old 'everything' behaviour)."""

from conftest import API, data
from secondme.application.common.paging import paginate


def test_paginate_helper():
    p = paginate(list(range(45)), page=3, page_size=20)
    assert p["items"] == list(range(40, 45)) and p["total"] == 45 and p["pages"] == 3
    assert paginate(list(range(45)), page=9, page_size=20)["page"] == 3  # clamped to the last page
    assert paginate(list(range(5)))["items"] == list(range(5))  # unpaged


def test_memories_are_paged(client):
    words = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel", "india", "juliet", "kilo", "lima",
             "mike", "november", "oscar", "papa", "quebec", "romeo", "sierra", "tango", "uniform", "victor", "whiskey"]
    for i, word in enumerate(words):  # distinct texts: near-duplicates would be merged into one memory
        data(client.post(f"{API}/memories", json={"content": f"{word} " + " ".join(words[(i + k) % 23] * (k + 1) for k in range(4)),
                                                  "project": "paging-proj", "kind": "fact"}))
    first = data(client.get(f"{API}/memories", params={"project": "paging-proj", "page": 1, "page_size": 10}))
    assert len(first["items"]) == 10 and first["total"] == 23 and first["pages"] == 3
    last = data(client.get(f"{API}/memories", params={"project": "paging-proj", "page": 3, "page_size": 10}))
    assert len(last["items"]) == 3
    assert not {m["id"] for m in first["items"]} & {m["id"] for m in last["items"]}
    everything = data(client.get(f"{API}/memories", params={"project": "paging-proj"}))  # MCP server's call
    assert len(everything["items"]) == 23


def test_library_is_paged(client):
    for i in range(7):
        data(client.post(f"{API}/resources/note", json={"title": f"Paging note {i}", "text": "pagingtopic body"}))
    page = data(client.get(f"{API}/resources", params={"q": "pagingtopic", "page": 2, "page_size": 5}))
    assert page["total"] == 7 and len(page["items"]) == 2 and page["page"] == 2
    assert len(data(client.get(f"{API}/resources", params={"q": "pagingtopic"}))["items"]) == 7
