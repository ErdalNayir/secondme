"""Web search backends (per workspace, Settings → Web search).

  duckduckgo  no key; default on a local install (best effort: DuckDuckGo may block automated
              queries from some networks — then use one of the others)
  searxng     self-hosted meta search (recommended for a shared server: queries stay in-house)
  tavily      API key — search API made for agents
  brave       API key — Brave Search API
"""

from __future__ import annotations

import html
import re
from urllib.parse import parse_qs, unquote, urlparse

import httpx

from secondme.application.common.interfaces import ISettingsStore, IWebSearch

UA = {"User-Agent": "Mozilla/5.0 (compatible; SecondMe/0.1; +https://github.com)"}


class WebSearch(IWebSearch):
    def __init__(self, store: ISettingsStore, default_provider: str, transport: httpx.AsyncBaseTransport | None = None):
        self._store = store
        self._default = default_provider  # "duckduckgo" locally, "" (off) on a server
        self._transport = transport  # tests inject a mock transport

    def _config(self) -> tuple[str, str, str]:
        settings = self._store.get()
        return (settings.get("search_provider") or self._default, settings.get("search_url") or "",
                settings.get("search_api_key") or "")

    def available(self) -> bool:
        provider, url, key = self._config()
        return provider == "duckduckgo" or (provider == "searxng" and bool(url)) or (provider in ("tavily", "brave") and bool(key))

    def provider_name(self) -> str:
        return self._config()[0] or "off"

    async def search(self, query: str, limit: int = 6) -> list[dict]:
        provider, url, key = self._config()
        if not self.available():
            raise RuntimeError("Web search is off — choose a provider in Settings")
        limit = max(1, min(limit, 10))
        async with httpx.AsyncClient(timeout=15, headers=UA, follow_redirects=True, transport=self._transport) as client:
            if provider == "searxng":
                r = await client.get(url.rstrip("/") + "/search", params={"q": query, "format": "json"})
                r.raise_for_status()
                items = [{"title": i.get("title", ""), "url": i.get("url", ""), "snippet": i.get("content", "")}
                         for i in r.json().get("results", [])]
            elif provider == "tavily":
                r = await client.post("https://api.tavily.com/search", json={"api_key": key, "query": query, "max_results": limit})
                r.raise_for_status()
                items = [{"title": i.get("title", ""), "url": i.get("url", ""), "snippet": i.get("content", "")}
                         for i in r.json().get("results", [])]
            elif provider == "brave":
                r = await client.get("https://api.search.brave.com/res/v1/web/search", params={"q": query, "count": limit},
                                     headers={"X-Subscription-Token": key, "Accept": "application/json"})
                r.raise_for_status()
                items = [{"title": i.get("title", ""), "url": i.get("url", ""), "snippet": i.get("description", "")}
                         for i in r.json().get("web", {}).get("results", [])]
            else:
                r = await client.post("https://html.duckduckgo.com/html/", data={"q": query})
                r.raise_for_status()
                if r.status_code == 202 or "anomaly" in r.text[:20000].lower():
                    raise RuntimeError("DuckDuckGo blocked automated search from this network — use SearXNG, Tavily "
                                       "or Brave in Settings > Web search")
                items = parse_duckduckgo(r.text)
        clean = []
        for item in items:
            if item["url"].startswith(("http://", "https://")) and item["url"] not in {c["url"] for c in clean}:
                clean.append({"title": _text(item["title"]), "url": item["url"], "snippet": _text(item["snippet"])[:300]})
        return clean[:limit]


_ANCHOR = re.compile(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', re.DOTALL)
_SNIPPET = re.compile(r'class="result__snippet"[^>]*>(.*?)</a>', re.DOTALL)


def parse_duckduckgo(page: str) -> list[dict]:
    anchors = list(_ANCHOR.finditer(page))
    results = []
    for index, match in enumerate(anchors):
        end = anchors[index + 1].start() if index + 1 < len(anchors) else len(page)
        snippet = _SNIPPET.search(page, match.end(), end)  # the snippet belongs to this result block
        url = html.unescape(match.group(1))
        if "duckduckgo.com/l/" in url:  # redirect wrapper -> real URL
            url = unquote(parse_qs(urlparse(url if url.startswith("http") else "https:" + url).query).get("uddg", [""])[0])
        results.append({"title": match.group(2), "url": url, "snippet": snippet.group(1) if snippet else ""})
    return results


def _text(value: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", value or ""))).strip()
