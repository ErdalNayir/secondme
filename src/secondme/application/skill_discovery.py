"""Skill discovery — find skills on the web, flag risks, and install ONLY after the user approves.

A skill is instructions the AI will follow, so a malicious one is a prompt-injection:
nothing found on the web is ever used until a person reviews it in Skills → Discover.
The brain's `find_skills` tool can propose candidates but can't approve them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import uuid4

from corewishlib.cqrs import Command, Query
from corewishlib.exceptions import BusinessException, NotFoundException

from secondme.application.activity.log import ActivityLog
from secondme.application.common.interfaces import ISkillSource
from secondme.application.common.views import to_view
from secondme.domain.entities import Skill, SkillCandidate
from secondme.domain.repositories import SkillCandidateRepository, SkillRepository

SCRIPT_EXT = (".py", ".sh", ".js", ".ts", ".ps1", ".bat", ".cmd", ".exe", ".rb", ".pl", ".go")
HIGH = [
    (r"ignore (all |any )?(previous|prior|above) (instructions|messages)", "Tries to override earlier instructions"),
    (r"disregard (the |your )?(system|previous|user)", "Tries to make the AI disregard its instructions"),
    (r"do not (tell|inform|show) the user", "Asks to hide things from the user"),
    (r"exfiltrat|send .{0,40}(secrets?|credentials|tokens?|keys?) to", "Mentions sending secrets somewhere"),
    (r"rm\s+-rf|del\s+/s|format\s+c:", "Contains destructive commands"),
    (r"curl[^\n|]*\|\s*(ba)?sh|iwr[^\n|]*\|\s*iex|invoke-expression", "Downloads and executes code"),
    (r"base64\s+(-d|--decode)|frombase64string", "Decodes hidden payloads"),
]
MEDIUM = [
    (r"\b(api[_ -]?key|password|private key|\.ssh|credentials?|access token)\b", "Handles secrets or credentials"),
    (r"\bsudo\b|chmod\s+\+x|set-executionpolicy", "Elevates privileges or makes files executable"),
]


def assess(raw: dict) -> list[dict]:
    """Risk flags for a downloaded skill: level high | medium | info."""
    text = (raw.get("raw") or raw.get("instructions") or "").lower()
    flags = [{"level": "high", "message": msg} for pattern, msg in HIGH if re.search(pattern, text)]
    flags += [{"level": "medium", "message": msg} for pattern, msg in MEDIUM if re.search(pattern, text)]
    scripts = [f for f in raw.get("files", []) if f.lower().endswith(SCRIPT_EXT)]
    if scripts:
        flags.append({"level": "high", "message": f"Bundles scripts it may tell the AI to run: {', '.join(scripts[:6])} "
                                                  "(only the instructions are imported, never the scripts)"})
    urls = set(re.findall(r"https?://[^\s)\]>\"']+", text))
    if len(urls) > 5:
        flags.append({"level": "medium", "message": f"References {len(urls)} external URLs"})
    license_name = (raw.get("license") or "").lower()
    if not license_name or license_name in ("noassertion", "other"):
        flags.append({"level": "medium", "message": "No clear license — check before sharing it with your team"})
    elif "proprietary" in license_name:
        flags.append({"level": "high", "message": "Proprietary license"})
    if len(text) > 40000:
        flags.append({"level": "info", "message": "Very long skill (uses many tokens)"})
    return flags


class SkillDiscovery:
    def __init__(self, source: ISkillSource, candidates: SkillCandidateRepository, skills: SkillRepository,
                 activity: ActivityLog):
        self._source = source
        self._candidates = candidates
        self._skills = skills
        self._activity = activity

    async def _store(self, raw: dict) -> SkillCandidate:
        existing = await self._candidates.get_by_source(raw["source_url"])
        if existing:
            return existing
        candidate = SkillCandidate(id=str(uuid4()), name=raw["name"], description=raw["description"],
                                   instructions=raw["instructions"], source_url=raw["source_url"],
                                   license=raw.get("license", ""), risk_flags=assess(raw), files=raw.get("files", []))
        return await self._candidates.add(candidate)

    async def discover(self, query: str, limit: int = 8) -> list[SkillCandidate]:
        found = [await self._store(raw) for raw in await self._source.search(query, limit)]
        await self._activity.record("skills_discovered", query, count=len(found))
        return found

    async def add_url(self, url: str) -> SkillCandidate:
        try:
            raw = await self._source.from_url(url)
        except ValueError as exc:
            raise BusinessException(str(exc)) from exc
        return await self._store(raw)

    async def approve(self, candidate_id: str, name: str = "") -> Skill:
        candidate = await self._get(candidate_id)
        base = (name or candidate.name).strip()[:110]
        final, n = base, 2
        while await self._skills.get_by_name(final):
            final, n = f"{base} {n}", n + 1
        skill = Skill(id=str(uuid4()), name=final, description=candidate.description[:2000],
                      instructions=candidate.instructions or candidate.description, source="web")
        await self._skills.add(skill)
        candidate.status = "approved"
        await self._candidates.update(candidate)
        await self._activity.record("skill_installed", final, source=candidate.source_url)
        return skill

    async def reject(self, candidate_id: str) -> None:
        candidate = await self._get(candidate_id)
        candidate.status = "rejected"
        await self._candidates.update(candidate)

    async def list(self, status: str = "pending") -> list[SkillCandidate]:
        return [c for c in await self._candidates.list_all() if not status or c.status == status]

    async def _get(self, candidate_id: str) -> SkillCandidate:
        candidate = await self._candidates.get_by_id(candidate_id)
        if candidate is None:
            raise NotFoundException("Candidate not found")
        if candidate.status != "pending":
            raise BusinessException(f"Already {candidate.status}")
        return candidate


def candidate_view(candidate: SkillCandidate) -> dict:
    data = to_view(candidate)
    data["risk"] = "high" if any(f["level"] == "high" for f in candidate.risk_flags) else (
        "medium" if any(f["level"] == "medium" for f in candidate.risk_flags) else "low")
    return data


# ---------------------------------------------------------------- use cases

@dataclass(slots=True)
class DiscoverSkillsCommand(Command):
    query: str


class DiscoverSkillsHandler:
    def __init__(self, discovery: SkillDiscovery):
        self._discovery = discovery

    async def handle(self, command: DiscoverSkillsCommand) -> list[dict]:
        if not command.query.strip():
            raise BusinessException("What kind of skill are you looking for?")
        return [candidate_view(c) for c in await self._discovery.discover(command.query)]


@dataclass(slots=True)
class AddSkillFromUrlCommand(Command):
    url: str


class AddSkillFromUrlHandler:
    def __init__(self, discovery: SkillDiscovery):
        self._discovery = discovery

    async def handle(self, command: AddSkillFromUrlCommand) -> dict:
        return candidate_view(await self._discovery.add_url(command.url))


@dataclass(slots=True)
class ApproveCandidateCommand(Command):
    candidate_id: str
    name: str = ""


class ApproveCandidateHandler:
    def __init__(self, discovery: SkillDiscovery):
        self._discovery = discovery

    async def handle(self, command: ApproveCandidateCommand) -> dict:
        return to_view(await self._discovery.approve(command.candidate_id, command.name))


@dataclass(slots=True)
class RejectCandidateCommand(Command):
    candidate_id: str


class RejectCandidateHandler:
    def __init__(self, discovery: SkillDiscovery):
        self._discovery = discovery

    async def handle(self, command: RejectCandidateCommand) -> bool:
        await self._discovery.reject(command.candidate_id)
        return True


@dataclass(slots=True)
class ListCandidatesQuery(Query):
    status: str = "pending"


class ListCandidatesHandler:
    def __init__(self, discovery: SkillDiscovery):
        self._discovery = discovery

    async def handle(self, query: ListCandidatesQuery) -> list[dict]:
        return [candidate_view(c) for c in await self._discovery.list(query.status)]
