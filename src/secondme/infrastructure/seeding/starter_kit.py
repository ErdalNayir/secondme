"""Starter kit: installed into every new personal workspace so it is useful immediately.

Three skills, three agents and one team per orchestration mode.
"""

from uuid import uuid4

from loguru import logger

from secondme.application.common.scope import Scope, use_scope
from secondme.domain.entities import AgentProfile, Skill, Team
from secondme.domain.entities.team import MODE_COOPERATIVE, MODE_HIERARCHICAL, MODE_SEQUENTIAL


async def install_starter_kit(container, scope: Scope) -> bool:
    with use_scope(scope):
        if await container.skills.list_all() or await container.agents.list_all():
            return False
        return await _install(container)


async def _install(container) -> bool:
    find_tool = Skill(
        id=str(uuid4()), name="Find the right tool",
        description="Pick the best tool/library the user already saved for a job.",
        instructions=(
            "1. Search the knowledge base (several keyword variations) for tools that solve: {{input}}\n"
            "2. Recommend the best 1-3 with one line each on why they fit and the URL.\n"
            "3. If nothing saved fits, say so and suggest what to look for."
        ),
        triggers=["tool for", "library for", "which tool", "recommend", "find a tool"],
        tools=["search_knowledge"],
    )
    summarize = Skill(
        id=str(uuid4()), name="Summarize URL",
        description="Read a web page, summarize it in 5 bullets and save it to the brain.",
        instructions="Read {{input}}, write a 5-bullet summary (what, why useful, how to start), then save it with save_url.",
        triggers=["summarize", "tldr"],
        tools=["read_url", "save_url"],
    )
    digest = Skill(
        id=str(uuid4()), name="Rediscover",
        description="Bring back useful things the user saved and forgot about.",
        instructions="List forgotten items, group them by theme and suggest one concrete use for each. Focus: {{input}}",
        triggers=["forget", "forgot", "forgotten", "rediscover", "digest"],
        tools=["recall_forgotten", "search_knowledge"],
    )
    skills = [find_tool, summarize, digest]

    scout = AgentProfile(
        id=str(uuid4()), name="Scout", role="a researcher who finds the right tools and prior art",
        system_prompt="Prefer what the user already saved; cite URLs. Be brief.",
        skill_ids=[find_tool.id], tools=["search_knowledge", "read_url"],
    )
    architect = AgentProfile(
        id=str(uuid4()), name="Architect", role="a pragmatic software architect",
        system_prompt="Design simple, incremental solutions: components, data flow, milestones.",
        tools=["search_knowledge"],
    )
    critic = AgentProfile(
        id=str(uuid4()), name="Critic", role="a sharp reviewer",
        system_prompt="Find risks, gaps and simpler alternatives. Be specific and constructive.",
    )
    agents = [scout, architect, critic]

    teams = [
        Team(id=str(uuid4()), name="Build Squad", goal="Plan how to build what the user asks for",
             mode=MODE_HIERARCHICAL, member_ids=[architect.id, scout.id, critic.id], supervisor_id=architect.id),
        Team(id=str(uuid4()), name="Research Pipeline", goal="Research -> design -> review",
             mode=MODE_SEQUENTIAL, member_ids=[scout.id, architect.id, critic.id]),
        Team(id=str(uuid4()), name="Idea Jam", goal="Brainstorm and refine ideas together",
             mode=MODE_COOPERATIVE, member_ids=[scout.id, architect.id, critic.id], rounds=1),
    ]

    for skill in skills:
        await container.skills.add(skill)
    for agent in agents:
        await container.agents.add(agent)
    for team in teams:
        await container.teams.add(team)
    logger.info("Starter kit installed (3 skills, 3 agents, 3 teams)")
    return True
