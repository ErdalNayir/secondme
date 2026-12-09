"""HttpWebFetcher — reads a page's title, description and visible text (httpx + stdlib parser)."""

import asyncio
import ipaddress
import re
import socket
from html.parser import HTMLParser
from urllib.parse import urlparse

import httpx
from loguru import logger

from secondme.application.common.interfaces import IWebFetcher, PageInfo

_MAX_BYTES = 2_000_000
_SKIP_TAGS = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form", "iframe", "template"}


class BlockedAddress(Exception):
    """The URL points at a private / loopback / link-local address (SSRF protection)."""


async def _guard(request: httpx.Request) -> None:
    """Runs for the first request AND every redirect: only public addresses are allowed."""
    host = request.url.host
    if request.url.scheme not in ("http", "https") or not host:
        raise BlockedAddress(f"Unsupported URL: {request.url}")
    infos = await asyncio.to_thread(socket.getaddrinfo, host, request.url.port or 443, proto=socket.IPPROTO_TCP)
    for info in infos:
        address = ipaddress.ip_address(info[4][0])
        if (address.is_private or address.is_loopback or address.is_link_local or address.is_reserved
                or address.is_multicast or address.is_unspecified):
            raise BlockedAddress(f"Blocked internal address {address} for {host}")


class HttpWebFetcher(IWebFetcher):
    def __init__(self, timeout: float = 12.0, allow_private: bool = True):
        self._timeout = timeout
        # On a shared server users must not reach internal services through the fetcher.
        self._hooks = {} if allow_private else {"request": [_guard]}

    async def fetch(self, url: str) -> PageInfo:
        if urlparse(url).scheme not in ("http", "https"):
            return PageInfo(url=url, ok=False, error="Only http(s) URLs can be fetched")
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, follow_redirects=True, event_hooks=self._hooks,
                headers={"User-Agent": "Mozilla/5.0 (compatible; SecondMe/0.1; personal knowledge app)"},
            ) as client:
                response = await client.get(url)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "")
            if "html" not in content_type and "text" not in content_type:
                return PageInfo(url=url, title=url.rsplit("/", 1)[-1], description=f"{content_type} file")
            parser = _PageParser()
            parser.feed(response.text[:_MAX_BYTES])
            text = re.sub(r"\s+", " ", " ".join(parser.text_parts)).strip()
            return PageInfo(
                url=str(response.url),
                title=(parser.og_title or parser.title).strip()[:480],
                description=(parser.og_description or parser.description).strip()[:1000],
                text=text[:20000],
            )
        except Exception as exc:
            logger.info(f"Fetch failed for {url}: {exc}")
            return PageInfo(url=url, ok=False, error=f"{type(exc).__name__}: {exc}")


class _PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.description = ""
        self.og_title = ""
        self.og_description = ""
        self.text_parts: list[str] = []
        self._in_title = False
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self._in_title = True
        elif tag in _SKIP_TAGS:
            self._skip_depth += 1
        elif tag == "meta":
            attributes = {k.lower(): (v or "") for k, v in attrs}
            key = (attributes.get("name") or attributes.get("property") or "").lower()
            content = attributes.get("content", "")
            if key == "description":
                self.description = content
            elif key == "og:title":
                self.og_title = content
            elif key == "og:description":
                self.og_description = content

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag in _SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip_depth and data.strip():
            self.text_parts.append(data.strip())
