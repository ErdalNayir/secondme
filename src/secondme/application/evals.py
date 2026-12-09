"""Skill evals — does a skill actually work, on which model, and did my edit make it better?

  cases     input + what a good answer looks like (+ must / must-not include phrases)
  run       a background job: every case on every chosen model, graded by
              * rule checks (must_include / must_not_include), and
              * an LLM judge (score 0-10 + reason) when a model is configured
            -> one EvalRun per model, kept as history for comparison.
  generate  drafts test cases from the skill's description (LLM; template offline).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import uuid4

from corewishlib.ai import Agent
from corewishlib.cqrs import Command, Query
from corewishlib.exceptions import BusinessException, NotFoundException
from corewishlib.validation import Validator

from secondme.application.brain.runtime import BrainRuntime
from secondme.application.common import progress
from secondme.application.common.interfaces import IModelProvider
from secondme.application.common.text import parse_json_block, truncate
from secondme.application.common.views import to_view
from secondme.application.jobs.service import JobService
from secondme.application.jobs.use_cases import job_view
from secondme.domain.entities import EvalCase, EvalRun, Job
from secondme.domain.repositories import EvalCaseRepository, EvalRunRepository, SkillRepository

JUDGE_PROMPT = """You grade the output of an AI skill against the user's expectations.
Reply with ONLY a JSON object: {"score": 0-10, "pass": true|false, "reason": "one short sentence"}.
10 = fully meets the expectations, 6 = acceptable, below 6 = fails."""

GENERATE_PROMPT = """You write test cases for an AI skill. Reply with ONLY a JSON array of 3 objects:
[{"name": "...", "input": "realistic user input", "expectations": "what a good answer must do",
  "must_include": ["short phrase that must appear"], "must_not_include": []}]
Cover a typical case, an edge case and a tricky case."""


class EvalService:
    def __init__(self, cases: EvalCaseRepository, runs: EvalRunRepository, skills: SkillRepository,
                 runtime: BrainRuntime, models: IModelProvider):
        self._cases = cases
        self._runs = runs
        self._skills = skills
        self._runtime = runtime
        self._models = models

    async def skill(self, skill_id: str):
        skill = await self._skills.get_by_id(skill_id)
        if skill is None:
            raise NotFoundException("Skill not found")
        return skill

    async def overview(self, skill_id: str) -> dict:
        await self.skill(skill_id)
        return {"cases": [to_view(c) for c in await self._cases.for_skill(skill_id)],
                "runs": [to_view(r) for r in (await self._runs.for_skill(skill_id))[:20]]}

    async def generate(self, skill_id: str) -> list[EvalCase]:
        skill = await self.skill(skill_id)
        drafts = None
        if self._models.is_online:
            agent = Agent(self._models.get_model(), system_prompt=GENERATE_PROMPT, max_iterations=1, name="eval-writer")
            result = await agent.run(f"Skill: {skill.name}\nDescription: {skill.description}\n\n"
                                     f"Instructions:\n{truncate(skill.instructions, 4000)}")
            drafts = parse_json_block(result.output)
        if not isinstance(drafts, list):
            drafts = [{"name": "Typical use", "input": f"A typical request for: {skill.description or skill.name}",
                       "expectations": f"Does what the skill describes: {skill.description}", "must_include": [],
                       "must_not_include": []}]
        created = []
        for d in drafts[:5]:
            if isinstance(d, dict) and d.get("input"):
                created.append(await self.add_case(skill_id, str(d.get("name") or "Case"), str(d["input"]),
                                                   str(d.get("expectations", "")), d.get("must_include") or [],
                                                   d.get("must_not_include") or []))
        return created

    async def add_case(self, skill_id: str, name: str, input_text: str, expectations: str = "",
                       must_include: list | None = None, must_not_include: list | None = None) -> EvalCase:
        await self.skill(skill_id)
        case = EvalCase(id=str(uuid4()), skill_id=skill_id, name=name[:200] or "Case", input=input_text,
                        expectations=expectations, must_include=[str(x) for x in must_include or [] if str(x).strip()],
                        must_not_include=[str(x) for x in must_not_include or [] if str(x).strip()])
        return await self._cases.add(case)

    async def delete_case(self, case_id: str) -> None:
        if not await self._cases.delete(case_id):
            raise NotFoundException("Case not found")

    # -- running ------------------------------------------------------------------

    async def run_job(self, job: Job) -> dict:
        skill = await self.skill(job.payload["skill_id"])
        cases = await self._cases.for_skill(skill.id)
        summary = []
        for provider_id in job.payload.get("provider_ids") or [""]:
            label = self._models.label(provider_id or None)
            results = []
            for number, case in enumerate(cases, start=1):
                progress.emit("step_start", f"{label}: case {number}/{len(cases)} · {case.name}", agent=label)
                run = await self._runtime.run_skill(skill, case.input, provider_id=provider_id, record=False)
                results.append(await self._grade(skill, case, run.output))
                progress.emit("step_done", f"{label}: {case.name} → {results[-1]['score']}/10", agent=label,
                              output=truncate(results[-1]["reason"], 300))
            score = round(sum(r["score"] for r in results) / len(results), 2) if results else 0.0
            eval_run = EvalRun(id=str(uuid4()), skill_id=skill.id, provider_id=provider_id, model_label=label, score=score,
                               passed=sum(r["passed"] for r in results), total=len(results), results=results)
            await self._runs.add(eval_run)
            summary.append({"model": label, "score": score, "passed": eval_run.passed, "total": eval_run.total})
        return {"skill": skill.name, "models": summary}

    async def _grade(self, skill, case: EvalCase, output: str) -> dict:
        lowered = output.lower()
        missing = [p for p in case.must_include if p.lower() not in lowered]
        forbidden = [p for p in case.must_not_include if p.lower() in lowered]
        checks_ok = not missing and not forbidden
        score, reason, judged = (10.0 if checks_ok else 0.0), "Rule checks only (no judge model)", False
        if self._models.is_online and case.expectations.strip():
            judge = Agent(self._models.get_model(), system_prompt=JUDGE_PROMPT, max_iterations=1, name="judge")
            verdict = parse_json_block((await judge.run(
                f"Skill: {skill.name} — {skill.description}\nInput: {case.input}\nExpectations: {case.expectations}\n\n"
                f"Output to grade:\n{truncate(output, 6000)}")).output)
            if isinstance(verdict, dict) and "score" in verdict:
                score = max(0.0, min(10.0, float(verdict["score"])))
                reason, judged = str(verdict.get("reason", ""))[:400], True
                if not checks_ok:
                    score = min(score, 4.0)  # a failed hard check caps the judge
        if missing:
            reason = f"Missing: {', '.join(missing)}. " + reason
        if forbidden:
            reason = f"Contains forbidden: {', '.join(forbidden)}. " + reason
        return {"case_id": case.id, "case": case.name, "output": truncate(output, 3000), "score": round(score, 1),
                "passed": checks_ok and score >= 6, "reason": reason, "judged": judged,
                "missing": missing, "forbidden": forbidden}


# ---------------------------------------------------------------- use cases

@dataclass(slots=True)
class EvalOverviewQuery(Query):
    skill_id: str


class EvalOverviewHandler:
    def __init__(self, evals: EvalService):
        self._evals = evals

    async def handle(self, query: EvalOverviewQuery) -> dict:
        return await self._evals.overview(query.skill_id)


@dataclass(slots=True)
class AddEvalCaseCommand(Command):
    skill_id: str
    name: str
    input: str
    expectations: str = ""
    must_include: list = field(default_factory=list)
    must_not_include: list = field(default_factory=list)


class AddEvalCaseCommandValidator(Validator):
    def __init__(self):
        super().__init__()
        self.rule_for("input", lambda c: c.input).not_empty().max_length(20000)


class AddEvalCaseHandler:
    def __init__(self, evals: EvalService):
        self._evals = evals

    async def handle(self, command: AddEvalCaseCommand) -> dict:
        return to_view(await self._evals.add_case(command.skill_id, command.name, command.input, command.expectations,
                                                  command.must_include, command.must_not_include))


@dataclass(slots=True)
class DeleteEvalCaseCommand(Command):
    case_id: str


class DeleteEvalCaseHandler:
    def __init__(self, evals: EvalService):
        self._evals = evals

    async def handle(self, command: DeleteEvalCaseCommand) -> bool:
        await self._evals.delete_case(command.case_id)
        return True


@dataclass(slots=True)
class GenerateEvalCasesCommand(Command):
    skill_id: str


class GenerateEvalCasesHandler:
    def __init__(self, evals: EvalService):
        self._evals = evals

    async def handle(self, command: GenerateEvalCasesCommand) -> list[dict]:
        return [to_view(c) for c in await self._evals.generate(command.skill_id)]


@dataclass(slots=True)
class RunEvalCommand(Command):
    skill_id: str
    provider_ids: list = field(default_factory=list)  # [] = default model; several = compare


class RunEvalHandler:
    def __init__(self, evals: EvalService, jobs: JobService, cases: EvalCaseRepository):
        self._evals = evals
        self._jobs = jobs
        self._cases = cases

    async def handle(self, command: RunEvalCommand) -> dict:
        skill = await self._evals.skill(command.skill_id)
        if not await self._cases.for_skill(skill.id):
            raise BusinessException("Add or generate test cases first")
        job = await self._jobs.create("skill_eval", f"Eval: {skill.name}",
                                      {"skill_id": skill.id, "provider_ids": list(command.provider_ids) or [""]})
        return job_view(job)
