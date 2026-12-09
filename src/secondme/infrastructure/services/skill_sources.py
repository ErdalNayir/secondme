"""Where skills come from on the web: GitHub (SKILL.md files) or any direct .md URL.

  search(query)  GitHub code search when GITHUB_TOKEN is set; otherwise repositories tagged
                 claude-skills / agent-skills plus the curated anthropics/skills repo.
  from_url(url)  a github.com blob/tree URL, raw.githubusercontent.com URL or any https .md URL.
Returns raw material only — risk analysis and approval happen in the application layer.
"""

from __future__ import annotations

import asyncio
import re
from urllib.parse import urlparse

import httpx
from loguru import logger

from secondme.application.common.interfaces import ISkillSource, IWebFetcher
from secondme.application.memory.service import parse_frontmatter

CURATED_REPOS = ("anthropics/skills",)
TOPICS = ("claude-skills", "agent-skills")
API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"


class GitHubSkillSource(ISkillSource):
    def __init__(self, token: str = "", fetcher: IWebFetcher | None = None, transport: httpx.AsyncBaseTransport | None = None):
        self._token = token
        self._fetcher = fetcher
        self._transport = transport

    def _client(self) -> httpx.AsyncClient:
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "SecondMe"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        return httpx.AsyncClient(timeout=20, headers=headers, follow_redirects=True, transport=self._transport)

    # -- search -----------------------------------------------------------------

    async def search(self, query: str, limit: int = 8) -> list[dict]:
        terms = [t for t in re.findall(r"[a-z0-9]+", query.lower()) if len(t) > 2]
        async with self._client() as client:
            locations: list[tuple[str, str]] = []  # (owner/repo, path)
            if self._token:
                r = await client.get(f"{API}/search/code", params={"q": f"{query} filename:SKILL.md", "per_page": 15})
                if r.status_code == 200:
                    locations += [(i["repository"]["full_name"], i["path"]) for i in r.json().get("items", [])]
            repos = list(CURATED_REPOS)
            for topic in TOPICS:
                r = await client.get(f"{API}/search/repositories", params={"q": f"{query} topic:{topic}", "per_page": 4})
                if r.status_code == 200:
                    repos += [i["full_name"] for i in r.json().get("items", [])]
            for repo in dict.fromkeys(repos):
                r = await client.get(f"{API}/repos/{repo}/git/trees/HEAD", params={"recursive": "1"})
                if r.status_code != 200:
                    continue
                paths = [n["path"] for n in r.json().get("tree", []) if n["path"].endswith("SKILL.md")]
                matching = [p for p in paths if not terms or any(t in p.lower() for t in terms)]
                locations += [(repo, p) for p in (matching or ([] if repo in CURATED_REPOS else paths))[:6]]
            results = await asyncio.gather(*(self._load(client, repo, path) for repo, path in
                                             list(dict.fromkeys(locations))[: limit * 2]))
        found = [r for r in results if r]
        if terms:  # best matches first
            found.sort(key=lambda s: -sum(t in (s["name"] + " " + s["description"]).lower() for t in terms))
        return found[:limit]

    async def _load(self, client: httpx.AsyncClient, repo: str, path: str) -> dict | None:
        try:
            r = await client.get(f"{RAW}/{repo}/HEAD/{path}")
            if r.status_code != 200:
                return None
            folder = path.rsplit("/", 1)[0] if "/" in path else ""
            files = await self._files(client, repo, folder)
            license_name = await self._repo_license(client, repo)
            return _parse(r.text, f"https://github.com/{repo}/blob/HEAD/{path}", files, license_name)
        except httpx.HTTPError as exc:
            logger.info(f"Skipping {repo}/{path}: {exc}")
            return None

    async def _files(self, client: httpx.AsyncClient, repo: str, folder: str) -> list[str]:
        r = await client.get(f"{API}/repos/{repo}/contents/{folder}")
        if r.status_code != 200 or not isinstance(r.json(), list):
            return []
        names = []
        for item in r.json():
            names.append(item["name"] + ("/" if item.get("type") == "dir" else ""))
        return names

    async def _repo_license(self, client: httpx.AsyncClient, repo: str) -> str:
        r = await client.get(f"{API}/repos/{repo}/license")
        return (r.json().get("license") or {}).get("spdx_id", "") if r.status_code == 200 else ""

    # -- direct URL -----------------------------------------------------------------

    async def from_url(self, url: str) -> dict:
        parsed = urlparse(url.strip())
        parts = [p for p in parsed.path.split("/") if p]
        async with self._client() as client:
            if parsed.netloc == "github.com" and len(parts) >= 4 and parts[2] in ("blob", "tree"):
                repo, path = f"{parts[0]}/{parts[1]}", "/".join(parts[4:])
                if parts[2] == "tree" or not path.endswith(".md"):
                    path = f"{path}/SKILL.md".lstrip("/")
                loaded = await self._load(client, repo, path)
                if loaded:
                    return loaded
                raise ValueError("No SKILL.md found at that GitHub location")
            if parsed.netloc == "raw.githubusercontent.com" and len(parts) >= 4:
                return await self._load(client, f"{parts[0]}/{parts[1]}", "/".join(parts[3:])) or _fail()
        if self._fetcher is None or parsed.scheme not in ("http", "https"):
            raise ValueError("Unsupported URL")
        page = await self._fetcher.fetch(url)  # SSRF-guarded on a server
        if not page.ok:
            raise ValueError(page.error or "Could not download")
        return _parse(page.text, url, [], "")


def _fail():
    raise ValueError("Could not download that SKILL.md")


def _parse(text: str, source_url: str, files: list[str], repo_license: str) -> dict:
    meta, body = parse_frontmatter(text)
    name = meta.get("name") or source_url.rstrip("/").split("/")[-2]
    return {"name": name[:120], "description": meta.get("description", "")[:2000], "instructions": body.strip()[:60000],
            "source_url": source_url, "license": meta.get("license") or repo_license, "files": files, "raw": text}
