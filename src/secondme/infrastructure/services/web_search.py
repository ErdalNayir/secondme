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

    async def search_images(self, query: str, limit: int = 6) -> list[dict]:
        """Pictures for "show me images of X". Uses the chosen provider; when it has no image search or fails,
        Wikimedia Commons (free, no key) answers instead."""
        provider, url, key = self._config()
        limit = max(1, min(limit, 20))
        items: list[dict] = []
        async with httpx.AsyncClient(timeout=15, headers=UA, follow_redirects=True, transport=self._transport) as client:
            try:
                if provider == "searxng" and url:
                    r = await client.get(url.rstrip("/") + "/search", params={"q": query, "format": "json", "categories": "images"})
                    r.raise_for_status()
                    items = [{"title": i.get("title", ""), "image": i.get("img_src", ""), "thumbnail": i.get("thumbnail_src", ""),
                              "source": i.get("url", "")} for i in r.json().get("results", [])]
                elif provider == "brave" and key:
                    r = await client.get("https://api.search.brave.com/res/v1/images/search", params={"q": query, "count": limit},
                                         headers={"X-Subscription-Token": key, "Accept": "application/json"})
                    r.raise_for_status()
                    items = [{"title": i.get("title", ""), "image": (i.get("properties") or {}).get("url", ""),
                              "thumbnail": (i.get("thumbnail") or {}).get("src", ""), "source": i.get("url", "")}
                             for i in r.json().get("results", [])]
                elif provider == "tavily" and key:
                    r = await client.post("https://api.tavily.com/search",
                                          json={"api_key": key, "query": query, "max_results": 5, "include_images": True})
                    r.raise_for_status()
                    for image in r.json().get("images", []):
                        described = isinstance(image, dict)
                        items.append({"title": image.get("description", "") if described else "",
                                      "image": image.get("url", "") if described else image, "thumbnail": "", "source": ""})
                elif provider in ("", "duckduckgo"):
                    items = await _duckduckgo_images(client, query)
            except (httpx.HTTPError, ValueError, KeyError, RuntimeError):
                items = []
            if not _clean_images(items):
                items = await _commons_images(client, query, limit)
        return _clean_images(items)[:limit]


async def _duckduckgo_images(client: httpx.AsyncClient, query: str) -> list[dict]:
    """DuckDuckGo image search: the search page gives a one-time token (vqd), the JSON endpoint the pictures."""
    page = await client.get("https://duckduckgo.com/", params={"q": query, "iax": "images", "ia": "images"})
    token = re.search(r"vqd=[\"']?([\w-]+)", page.text)
    if not token:
        raise RuntimeError("DuckDuckGo gave no search token")
    r = await client.get("https://duckduckgo.com/i.js",
                         params={"l": "wt-wt", "o": "json", "q": query, "vqd": token.group(1), "f": ",,,,,", "p": "1"},
                         headers={"Referer": "https://duckduckgo.com/"})
    r.raise_for_status()
    return [{"title": i.get("title", ""), "image": i.get("image", ""), "thumbnail": i.get("thumbnail", ""),
             "source": i.get("url", "")} for i in r.json().get("results", [])]


async def _commons_images(client: httpx.AsyncClient, query: str, limit: int) -> list[dict]:
    """Wikimedia Commons: free pictures, no key, works from any network."""
    try:
        r = await client.get("https://commons.wikimedia.org/w/api.php", params={
            "action": "query", "format": "json", "generator": "search", "gsrsearch": f"{query} filetype:bitmap",
            "gsrnamespace": 6, "gsrlimit": limit, "prop": "imageinfo", "iiprop": "url", "iiurlwidth": 640})
        r.raise_for_status()
        pages = sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    except (httpx.HTTPError, ValueError):
        return []
    items = []
    for page in pages:
        info = (page.get("imageinfo") or [{}])[0]
        items.append({"title": re.sub(r"^File:|\.\w+$", "", page.get("title", "")),
                      "image": info.get("thumburl") or info.get("url", ""), "thumbnail": info.get("thumburl", ""),
                      "source": info.get("descriptionurl", "")})
    return items


def _clean_images(items: list[dict]) -> list[dict]:
    """Only http(s) pictures, no duplicates; protocol-relative links (//host/...) become https."""
    def absolute(link: str) -> str:
        link = link or ""
        link = "https:" + link if link.startswith("//") else link
        return link if link.startswith(("http://", "https://")) else ""

    clean, seen = [], set()
    for item in items:
        image = absolute(item.get("image", "")) or absolute(item.get("thumbnail", ""))
        if not image or image in seen:
            continue
        seen.add(image)
        clean.append({"title": _text(item.get("title", ""))[:120], "image": image,
                      "thumbnail": absolute(item.get("thumbnail", "")), "source": absolute(item.get("source", ""))})
    return clean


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
