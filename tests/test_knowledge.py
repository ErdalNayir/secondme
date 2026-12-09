"""Knowledge: save URL/note, dedupe, search, bookmark import, map, open tracking."""

from conftest import data

API = "/api/v1"

BOOKMARKS = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<DL><p>
  <DT><H3>Bookmarks bar</H3>
  <DL><p>
    <DT><H3>AI Tools</H3>
    <DL><p>
      <DT><A HREF="https://example.com/agent-kit" ADD_DATE="1">Agent Kit - build LLM agents</A>
      <DT><A HREF="https://example.com/vector-store">Vector store for RAG</A>
    </DL><p>
    <DT><A HREF="javascript:void(0)">bookmarklet</A>
  </DL><p>
</DL><p>"""


def test_save_url_enriches_and_dedupes(client):
    first = data(client.post(f"{API}/resources/url", json={"url": "https://example.com/pdfmagic", "note": "for invoices"}))
    assert first["created"] is True
    resource = first["resource"]
    assert resource["title"].startswith("PdfMagic")
    assert "python" in resource["tags"]
    assert resource["category"] == "library"

    again = data(client.post(f"{API}/resources/url", json={"url": "https://example.com/pdfmagic"}))
    assert again["created"] is False


def test_invalid_url_rejected(client):
    assert client.post(f"{API}/resources/url", json={"url": "not a url at all"}).status_code == 422


def test_note_and_search(client):
    data(client.post(f"{API}/resources/note", json={"title": "Deploy idea", "text": "Use helm charts on kubernetes"}))
    hits = data(client.get(f"{API}/resources", params={"q": "kubernetes helm"}))["items"]
    assert hits and hits[0]["title"] == "Deploy idea"
    assert "devops" in hits[0]["tags"]


def test_import_bookmarks_uses_folders_as_tags(client):
    files = {"file": ("bookmarks.html", BOOKMARKS, "text/html")}
    result = data(client.post(f"{API}/resources/import/bookmarks", files=files))
    assert result == {"imported": 2, "skipped": 1}
    hits = data(client.get(f"{API}/resources", params={"tag": "ai-tools"}))["items"]
    assert {h["url"] for h in hits} == {"https://example.com/agent-kit", "https://example.com/vector-store"}


def test_graph_and_open_tracking(client):
    graph = data(client.get(f"{API}/resources/graph"))
    types = {n["type"] for n in graph["nodes"]}
    assert {"url", "tag", "skill"} <= types and graph["edges"]

    resource_id = data(client.get(f"{API}/resources"))["items"][0]["id"]
    opened = data(client.post(f"{API}/resources/{resource_id}/open"))
    assert opened["open_count"] == 1


def test_dashboard(client):
    dashboard = data(client.get(f"{API}/activity/dashboard"))
    assert dashboard["totals"]["resources"] >= 1
    assert dashboard["ai"]["online"] is False
    assert len(dashboard["activity_by_day"]) == 14
