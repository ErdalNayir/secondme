"""Builder — "tell me what you want to create" -> skills + agents + a team.

The blueprint is generated from the description, grounded in the user's own
knowledge base (related saved tools/libraries) and existing skills. It is
returned as a preview first; `apply()` persists it.
"""

from __future__ import annotations

from uuid import uuid4

from loguru import logger

from corewishlib.ai import Agent

from secondme.application.activity.log import ActivityLog
from secondme.application.brain.runtime import ORCHESTRATION_TOOLS, BrainRuntime
from secondme.application.common.interfaces import IModelProvider
from secondme.application.common.text import normalize_tags, parse_json_block, tokenize, truncate
from secondme.domain.entities import AgentProfile, Skill, Team
from secondme.domain.entities.team import MODE_HIERARCHICAL, TEAM_MODES
from secondme.domain.repositories import AgentRepository, SkillRepository, TeamRepository

BUILDER_PROMPT = """You design AI agent setups for SecondMe, a personal AI brain app.
From the user's description, design reusable skills, specialised agents and one team that together
deliver what the user wants. Reuse the user's saved resources (listed) when they fit.

Reply with ONLY a JSON object of this shape:
{
  "summary": "one paragraph: the plan and how the team will work",
  "skills": [{"name": str, "description": str, "instructions": "step-by-step procedure; may use {{input}}",
              "triggers": [keywords that should auto-run it], "tools": [tool names]}],
  "agents": [{"name": str, "role": "short role", "system_prompt": str, "skills": [skill names], "tools": [tool names]}],
  "team": {"name": str, "goal": str, "mode": "sequential" | "hierarchical" | "cooperative",
           "members": [agent names, in order], "supervisor": "agent name or empty", "rounds": 2}
}
Use 1-3 skills and 2-4 agents. Pick the mode that fits: sequential for pipelines, hierarchical when a lead
should plan and delegate, cooperative for brainstorming/review."""


class Builder:
    def __init__(
        self,
        runtime: BrainRuntime,
        skills: SkillRepository,
        agents: AgentRepository,
        teams: TeamRepository,
        activity: ActivityLog,
        models: IModelProvider,
    ):
        self._runtime = runtime
        self._skills = skills
        self._agents = agents
        self._teams = teams
        self._activity = activity
        self._models = models

    async def generate(self, description: str) -> dict:
        related = [r for r, _ in await self._runtime.knowledge.search(description, limit=6)]
        related_view = [{"id": r.id, "title": r.title, "url": r.url, "summary": r.summary} for r in related]
        tool_names = [t["name"] for t in self._runtime.tool_catalog() if not t["orchestration"]]

        blueprint = None
        if self._models.is_online:
            existing = [s.name for s in await self._skills.list_all()]
            prompt = (
                f"What the user wants to create:\n{description}\n\n"
                f"Available tool names: {', '.join(tool_names)}\n"
                f"Existing skills (reuse by name if useful): {', '.join(existing) or 'none'}\n"
                "Related resources from the user's knowledge base:\n"
                + ("\n".join(f"- {r['title']} ({r['url']}): {r['summary']}" for r in related_view) or "none")
            )
            try:
                agent = Agent(self._models.get_model(), system_prompt=BUILDER_PROMPT, max_iterations=1, name="builder")
                blueprint = parse_json_block((await agent.run(prompt)).output)
            except Exception as exc:
                logger.warning(f"Builder LLM call failed, using the offline template: {exc}")
        from_llm = isinstance(blueprint, dict)
        if not from_llm:
            blueprint = _offline_blueprint(description, related_view)

        blueprint = _normalize(blueprint, tool_names)
        blueprint["related_resources"] = related_view
        blueprint["description"] = description
        blueprint["generated_by"] = "llm" if from_llm else "template"
        return blueprint

    async def apply(self, blueprint: dict) -> dict:
        """Persist a (possibly user-edited) blueprint. Names that already exist get a suffix."""
        blueprint = _normalize(blueprint, [t["name"] for t in self._runtime.tool_catalog()])
        skill_ids: dict[str, str] = {}
        created = {"skills": [], "agents": [], "team": None}

        for spec in blueprint["skills"]:
            existing = await self._skills.get_by_name(spec["name"])
            if existing:  # reuse an existing skill of the same name
                skill_ids[spec["name"].lower()] = existing.id
                continue
            skill = Skill(id=str(uuid4()), name=spec["name"], description=spec["description"],
                          instructions=spec["instructions"], triggers=spec["triggers"], tools=spec["tools"])
            await self._skills.add(skill)
            skill_ids[skill.name.lower()] = skill.id
            created["skills"].append({"id": skill.id, "name": skill.name})

        agent_ids: dict[str, str] = {}
        for spec in blueprint["agents"]:
            name = await self._unique_name(self._agents, spec["name"])
            agent = AgentProfile(
                id=str(uuid4()), name=name, role=spec["role"], system_prompt=spec["system_prompt"],
                skill_ids=[skill_ids[s.lower()] for s in spec["skills"] if s.lower() in skill_ids],
                tools=spec["tools"],
            )
            await self._agents.add(agent)
            agent_ids[spec["name"].lower()] = agent.id
            created["agents"].append({"id": agent.id, "name": agent.name})

        team_spec = blueprint.get("team")
        if team_spec and agent_ids:
            members = [agent_ids[m.lower()] for m in team_spec["members"] if m.lower() in agent_ids] or list(agent_ids.values())
            team = Team(
                id=str(uuid4()), name=await self._unique_name(self._teams, team_spec["name"]), goal=team_spec["goal"],
                mode=team_spec["mode"], member_ids=members,
                supervisor_id=agent_ids.get(team_spec.get("supervisor", "").lower(), ""), rounds=team_spec["rounds"],
            )
            await self._teams.add(team)
            created["team"] = {"id": team.id, "name": team.name}

        await self._activity.record("built", blueprint.get("description") or "blueprint", created=created)
        return created

    @staticmethod
    async def _unique_name(repository, name: str) -> str:
        candidate, counter = name, 2
        while await repository.get_by_name(candidate):
            candidate, counter = f"{name} {counter}", counter + 1
        return candidate


# ---------------------------------------------------------------------------

def _normalize(blueprint: dict, tool_names: list[str]) -> dict:
    """Coerce an LLM/user blueprint into the exact shape apply() expects."""
    allowed = set(tool_names) - ORCHESTRATION_TOOLS

    def tools(values) -> list[str]:
        return [t for t in (values or []) if t in allowed]

    skills = []
    for raw in blueprint.get("skills") or []:
        if isinstance(raw, dict) and raw.get("name"):
            skills.append({
                "name": truncate(str(raw["name"]), 110), "description": str(raw.get("description", "")),
                "instructions": str(raw.get("instructions") or raw.get("description") or ""),
                "triggers": normalize_tags(raw.get("triggers")), "tools": tools(raw.get("tools")),
            })
    agents = []
    for raw in blueprint.get("agents") or []:
        if isinstance(raw, dict) and raw.get("name"):
            agents.append({
                "name": truncate(str(raw["name"]), 110), "role": str(raw.get("role") or "a helpful specialist"),
                "system_prompt": str(raw.get("system_prompt", "")),
                "skills": [str(s) for s in raw.get("skills") or []], "tools": tools(raw.get("tools")),
            })
    team = blueprint.get("team")
    if isinstance(team, dict) and team.get("name"):
        team = {
            "name": truncate(str(team["name"]), 110), "goal": str(team.get("goal", "")),
            "mode": team.get("mode") if team.get("mode") in TEAM_MODES else MODE_HIERARCHICAL,
            "members": [str(m) for m in team.get("members") or [a["name"] for a in agents]],
            "supervisor": str(team.get("supervisor") or ""),
            "rounds": int(team.get("rounds") or 2),
        }
    else:
        team = None
    return {**blueprint, "summary": str(blueprint.get("summary", "")), "skills": skills, "agents": agents, "team": team}


def _offline_blueprint(description: str, related: list[dict]) -> dict:
    """A sensible starter team when no LLM is configured."""
    words = [w for w in tokenize(description) if len(w) > 3][:3]
    topic = " ".join(w.capitalize() for w in words) or "Project"
    refs = "\n".join(f"- {r['title']}: {r['url']}" for r in related) or "- (nothing related saved yet)"
    return {
        "summary": (f"Starter setup for “{truncate(description, 120)}”: a Planner leads, a Researcher digs through "
                    "your saved knowledge and the web, a Builder drafts the deliverable and a Reviewer checks it. "
                    "Connect an AI provider in Settings to get a tailored design."),
        "skills": [{
            "name": f"Plan {topic}",
            "description": f"Turn the idea into a concrete plan: {truncate(description, 160)}",
            "instructions": ("1. Restate the goal for: {{input}}\n2. Search the knowledge base for related tools.\n"
                             "3. List components, tools/libraries to use (prefer saved ones), and milestones.\n"
                             f"Related saved resources:\n{refs}"),
            "triggers": [w for w in words][:3] + ["plan"],
            "tools": ["search_knowledge"],
        }],
        "agents": [
            {"name": f"{topic} Planner", "role": "the team lead who plans and delegates",
             "system_prompt": "Plan the work, delegate clearly, and merge results into one deliverable.",
             "skills": [f"Plan {topic}"], "tools": ["search_knowledge"]},
            {"name": f"{topic} Researcher", "role": "a researcher who finds the best tools and prior art",
             "system_prompt": "Prefer tools the user already saved. Cite URLs.",
             "skills": [], "tools": ["search_knowledge", "read_url"]},
            {"name": f"{topic} Builder", "role": "an engineer who drafts the implementation",
             "system_prompt": "Produce concrete steps, code skeletons and commands.",
             "skills": [], "tools": ["search_knowledge", "save_note"]},
            {"name": f"{topic} Reviewer", "role": "a critical reviewer",
             "system_prompt": "Find gaps, risks and simpler alternatives.", "skills": [], "tools": []},
        ],
        "team": {"name": f"{topic} Team", "goal": description, "mode": MODE_HIERARCHICAL,
                 "members": [f"{topic} Planner", f"{topic} Researcher", f"{topic} Builder", f"{topic} Reviewer"],
                 "supervisor": f"{topic} Planner", "rounds": 2},
    }
