"""Background work, runners, semantic index, skill discovery and skill evals."""

from dataclasses import dataclass, field
from datetime import datetime

from corewishlib.utils import utc_now_naive

JOB_QUEUED, JOB_RUNNING, JOB_DONE, JOB_FAILED, JOB_CANCELLED = "queued", "running", "done", "failed", "cancelled"
JOB_FINAL = (JOB_DONE, JOB_FAILED, JOB_CANCELLED)
JOB_WAITING = "waiting"  # an action an agent prepared (e.g. send an email): runs only after the person approves


@dataclass(slots=True)
class Job:
    """A long-running unit of work (team run, skill eval, re-index, a worker task for a runner).

    `events` is the live progress feed the UI polls; `result` is the final outcome.
    A job with a runner_id is executed by that user's local runner, not by the server.
    """

    id: str
    kind: str  # team_run | agent_run | skill_run | skill_eval | reindex | worker_task
    title: str = ""
    status: str = JOB_QUEUED
    payload: dict = field(default_factory=dict)
    result: dict = field(default_factory=dict)
    events: list = field(default_factory=list)
    error: str = ""
    runner_id: str = ""
    parent_id: str = ""
    created_at: datetime = field(default_factory=utc_now_naive)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    workspace_id: str = ""
    created_by: str = ""


@dataclass(slots=True)
class Runner:
    """A user's computer running `secondme-client runner` (executes worker agents locally)."""

    id: str
    user_id: str
    name: str
    platform: str = ""
    last_seen_at: datetime | None = None
    created_at: datetime = field(default_factory=utc_now_naive)


@dataclass(slots=True)
class Embedding:
    """Semantic vector of a resource or memory (pgvector on Postgres, JSON on SQLite)."""

    id: str
    owner_type: str  # resource | memory
    owner_id: str
    model: str
    vector: list = field(default_factory=list)
    content_hash: str = ""
    created_at: datetime = field(default_factory=utc_now_naive)
    workspace_id: str = ""
    created_by: str = ""


@dataclass(slots=True)
class SkillCandidate:
    """A skill found on the web, waiting for the user's review. Never used before approval."""

    id: str
    name: str
    description: str = ""
    instructions: str = ""
    source_url: str = ""
    license: str = ""
    risk_flags: list = field(default_factory=list)
    files: list = field(default_factory=list)
    status: str = "pending"  # pending | approved | rejected
    created_at: datetime = field(default_factory=utc_now_naive)
    workspace_id: str = ""
    created_by: str = ""


@dataclass(slots=True)
class EvalCase:
    """One test case for a skill: an input and what a good answer looks like."""

    id: str
    skill_id: str
    name: str
    input: str
    expectations: str = ""
    must_include: list = field(default_factory=list)
    must_not_include: list = field(default_factory=list)
    created_at: datetime = field(default_factory=utc_now_naive)
    workspace_id: str = ""
    created_by: str = ""


@dataclass(slots=True)
class EvalRun:
    """Result of running all of a skill's cases on one model."""

    id: str
    skill_id: str
    provider_id: str = ""
    model_label: str = ""
    score: float = 0.0  # 0..10 average
    passed: int = 0
    total: int = 0
    results: list = field(default_factory=list)
    created_at: datetime = field(default_factory=utc_now_naive)
    workspace_id: str = ""
    created_by: str = ""
