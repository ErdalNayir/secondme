"""Service container: builds services and the CQRS mediator.

Instantiated once in the FastAPI lifespan and exposed as
`app.state.container`. Command/query handlers (and their validators) are
discovered automatically by `Mediator.register_package()`, which injects
dependencies by type from the service map below.
"""

from pathlib import Path

from corewishlib.cqrs import LoggingBehavior, Mediator
from corewishlib.events import EventBus
from corewishlib.process import HealthTracker
from corewishlib.validation import ValidationBehavior

from secondme.application.activity.log import ActivityLog
from secondme.application.audit.behavior import AuditBehavior
from secondme.application.audit.service import AuditLog
from secondme.application.automation.custom_tools import CustomToolService
from secondme.application.automation.watches import WatchService
from secondme.application.brain.builder import Builder
from secondme.application.brain.runtime import BrainRuntime
from secondme.application.code.assistant import CodeAssistant
from secondme.application.code.editor import EditorBridge
from secondme.application.common.behaviors import PermissionBehavior, ProviderErrorBehavior
from secondme.application.common.interfaces import (
    IBackgroundService,
    ICertificateInspector,
    ICodeRunner,
    IGoogleAppCredentials,
    IHostRunner,
    ILocationService,
    IModelCatalog,
    IModelProvider,
    ISettingsStore,
    IWebFetcher,
)
from secondme.application.connectors.service import ConnectorService
from secondme.application.evals import EvalService
from secondme.application.identity.service import IdentityService
from secondme.application.jobs.dispatch import make_git_dispatch, make_remote_workers, register_run_handlers
from secondme.application.jobs.service import JobService
from secondme.application.knowledge.semantic import SemanticIndex, memory_text, resource_text
from secondme.application.knowledge.service import KnowledgeService
from secondme.application.memory.service import MemoryService
from secondme.application.notifications.service import Notifier
from secondme.application.skill_discovery import SkillDiscovery
from secondme.domain.repositories import (
    ActivityRepository,
    AgentRepository,
    EvalCaseRepository,
    MemoryRepository,
    NotificationRepository,
    ResourceRepository,
    SkillRepository,
    TeamRepository,
)
from secondme.infrastructure import security
from secondme.infrastructure.connectors.factory import ConnectorFactory, Crypto
from secondme.infrastructure.connectors.google_app import GoogleAppCredentials
from secondme.infrastructure.connectors.microsoft import OAuthAppCredentials
from secondme.infrastructure.database.session import SessionLocal, create_schema
from secondme.infrastructure.repositories.sql_repositories import (
    SqlActivityRepository,
    SqlAgentRepository,
    SqlAuditRepository,
    SqlConnectionRepository,
    SqlCustomToolRepository,
    SqlEmbeddingRepository,
    SqlEvalCaseRepository,
    SqlEvalRunRepository,
    SqlJobRepository,
    SqlMembershipRepository,
    SqlMemoryRepository,
    SqlNotificationRepository,
    SqlResourceRepository,
    SqlRunnerRepository,
    SqlSkillCandidateRepository,
    SqlSkillRepository,
    SqlTeamRepository,
    SqlTokenRepository,
    SqlUserRepository,
    SqlWatchRepository,
    SqlWorkspaceRepository,
)
from secondme.infrastructure.seeding.starter_kit import install_starter_kit
from secondme.infrastructure.services.background import BackgroundService
from secondme.infrastructure.services.code_chat_store import FileCodeChatStore
from secondme.infrastructure.services.embedder import OpenAICompatibleEmbedder
from secondme.infrastructure.services.host_runner import HostRunner
from secondme.infrastructure.services.image_generator import OpenAICompatibleImageGenerator
from secondme.infrastructure.services.integrations import IntegrationService
from secondme.infrastructure.services.job_queue import make_queue
from secondme.infrastructure.services.location import LocationService
from secondme.infrastructure.services.mcp_client import McpClient
from secondme.infrastructure.services.model_provider import ModelCatalog, ModelProvider
from secondme.infrastructure.services.sandbox import CodeRunner
from secondme.infrastructure.services.settings_store import DbSettingsStore
from secondme.infrastructure.services.skill_sources import GitHubSkillSource
from secondme.infrastructure.services.tls import CertificateInspector
from secondme.infrastructure.services.web_fetcher import HttpWebFetcher
from secondme.infrastructure.services.web_search import WebSearch
from secondme.infrastructure.services.workers import WorkerRunner


class ServiceContainer:
    def __init__(self, settings):
        self.settings = settings
        self.health_tracker = HealthTracker()
        self.event_bus = EventBus()

        # --- Repositories ---
        self.resources = SqlResourceRepository(SessionLocal)
        self.skills = SqlSkillRepository(SessionLocal)
        self.agents = SqlAgentRepository(SessionLocal)
        self.teams = SqlTeamRepository(SessionLocal)
        self.activity_repository = SqlActivityRepository(SessionLocal)
        self.memories = SqlMemoryRepository(SessionLocal)
        # identity (not workspace-scoped)
        self.users = SqlUserRepository(SessionLocal)
        self.workspaces = SqlWorkspaceRepository(SessionLocal)
        self.memberships = SqlMembershipRepository(SessionLocal)
        self.tokens = SqlTokenRepository(SessionLocal)
        # background work, semantic index, discovery, evals
        self.job_repository = SqlJobRepository(SessionLocal)
        self.runners = SqlRunnerRepository(SessionLocal)
        self.embeddings = SqlEmbeddingRepository(SessionLocal)
        self.skill_candidates = SqlSkillCandidateRepository(SessionLocal)
        self.eval_cases = SqlEvalCaseRepository(SessionLocal)
        self.eval_runs = SqlEvalRunRepository(SessionLocal)
        self.connections = SqlConnectionRepository(SessionLocal)
        self.audit_events = SqlAuditRepository(SessionLocal)
        self.notifications = SqlNotificationRepository(SessionLocal)
        self.watch_repository = SqlWatchRepository(SessionLocal)
        self.custom_tools = SqlCustomToolRepository(SessionLocal)

        # --- Ports -> adapters ---
        self.settings_store = DbSettingsStore(SessionLocal)  # per workspace, keys encrypted
        self.models = ModelProvider(self.settings_store)
        self.fetcher = HttpWebFetcher(timeout=settings.FETCH_TIMEOUT_SECONDS, allow_private=settings.allow_private_fetch)
        self.integrations = IntegrationService(settings.home_dir)
        self.background = BackgroundService(settings.PORT, is_server=settings.is_server)
        self.location = LocationService(settings.home_dir, is_server=settings.is_server,  # "near me", weather
                                        refresh_minutes=settings.LOCATION_REFRESH_MINUTES)

        # --- Application services ---
        self.activity = ActivityLog(self.activity_repository)
        self.audit = AuditLog(self.audit_events)  # who changed what (owners / admins)
        self.notifier = Notifier(self.notifications, self.memberships)  # alarms: pop-up, bell, tray
        self.embedder = OpenAICompatibleEmbedder(self.settings_store)
        self.semantic = SemanticIndex(self.embeddings, self.embedder)
        self.knowledge = KnowledgeService(self.resources, self.activity, self.fetcher, self.models, self.semantic)
        self.memory = MemoryService(self.memories, self.knowledge, self.activity, self.semantic)
        self.workers = WorkerRunner(self.models, is_server=settings.is_server,
                                    projects_dir=Path(settings.PROJECTS_DIR).expanduser() if settings.PROJECTS_DIR else None)
        self.runtime = BrainRuntime(self.knowledge, self.skills, self.agents, self.teams, self.activity,
                                    self.models, self.fetcher, self.memory, self.workers)
        self.builder = Builder(self.runtime, self.skills, self.agents, self.teams, self.activity, self.models)
        # the VS Code extension: the agent runs here, its file / terminal tools run in the person's editor
        self.editor_bridge = EditorBridge()
        # the desktop app runs a shared server's worker agents on this computer (no `secondme-client runner`)
        self.host_runner = HostRunner(settings.home_dir, settings.PORT, is_server=settings.is_server)
        self.images = OpenAICompatibleImageGenerator(self.settings_store)  # create_image (brain + VS Code)
        self.runtime.images = self.images
        self.code_assistant = CodeAssistant(self.runtime, self.models, self.memory, self.activity, self.editor_bridge,
                                            compact_at=settings.CODE_COMPACT_TOKENS, max_steps=settings.CODE_MAX_STEPS,
                                            images=self.images,
                                            chats=FileCodeChatStore(settings.home_dir))  # session history
        self.web_search = WebSearch(self.settings_store, default_provider="" if settings.is_server else "duckduckgo")
        self.discovery = SkillDiscovery(GitHubSkillSource(settings.GITHUB_TOKEN, self.fetcher), self.skill_candidates,
                                        self.skills, self.activity)
        self.runtime.web = self.web_search
        self.runtime.location = self.location
        self.runtime.discovery = self.discovery
        self.jobs = JobService(self.job_repository, self.runners, self.memberships, make_queue(settings.REDIS_URL))
        register_run_handlers(self.jobs, self.runtime, self.teams, self.agents, self.skills)
        self.runtime.remote_workers = make_remote_workers(self.jobs, self.runners, self.models, self.workers)

        async def reindex(job):
            items = [("resource", r.id, resource_text(r)) for r in await self.resources.list_all()]
            items += [("memory", m.id, memory_text(m)) for m in await self.memories.list_for(None)]
            return await self.semantic.reindex(items)

        self.jobs.register("reindex", reindex)
        self.evals = EvalService(self.eval_cases, self.eval_runs, self.skills, self.runtime, self.models)
        self.jobs.register("skill_eval", self.evals.run_job)
        # connectors: GitHub, Azure DevOps, Google + git (locally or on the user's runner)
        self.connectors = ConnectorService(self.connections, self.activity,
                                           ConnectorFactory(settings.GIT_ALLOWED_PROTOCOLS), Crypto(),
                                           is_server=settings.is_server, allowed_hosts=settings.connector_allowed_hosts)
        self.connectors.git_dispatch = make_git_dispatch(self.jobs, self.runners)
        self.runtime.connectors = self.connectors
        self.connectors.audit, self.connectors.notifier = self.audit, self.notifier
        self.google_app = GoogleAppCredentials(settings.home_dir, settings.GOOGLE_CLIENT_ID, settings.GOOGLE_CLIENT_SECRET)
        self.connectors.google_app = self.google_app
        self.microsoft_app = OAuthAppCredentials(settings.home_dir, "microsoft", settings.MICROSOFT_CLIENT_ID,
                                                 settings.MICROSOFT_CLIENT_SECRET, settings.MICROSOFT_TENANT)
        self.connectors.microsoft_app = self.microsoft_app
        self.connectors.jobs = self.jobs
        self.runtime.jobs = self.jobs

        async def gmail_send(job):  # runs only after the person approved it (see /approvals)
            p = job.payload
            client = await self.connectors.use("google", p.get("connection", ""))
            sent = await client.gmail_send(p["to"], p["subject"], p["body"], p.get("cc", ""))
            await self.audit.record("email_sent", f"{p['to']}: {p['subject']}", to=p["to"], subject=p["subject"])
            return sent

        self.jobs.register("gmail_send", gmail_send)
        self.connectors.settings_store = self.settings_store

        async def calendar_create(job):  # runs only after the person approved it
            p = job.payload
            client = await self.connectors.use("google", p.get("connection", ""))
            event = await client.calendar_create_event(p["summary"], p["start"], p["end"], p.get("description", ""),
                                                       p.get("attendees") or [], p.get("timezone") or "Europe/Istanbul")
            await self.audit.record("calendar_event_created", p["summary"], start=p["start"], attendees=p.get("attendees"))
            return event

        self.jobs.register("calendar_create", calendar_create)
        self.watches = WatchService(self.watch_repository, self.memberships, self.connectors, self.notifier)
        self.connectors.watches = self.watches
        # the brain writes and runs code; people (and the brain, with approval) add tools without code changes
        self.code_runner = CodeRunner(settings.home_dir, enabled=settings.code_runner_enabled,
                                      timeout=settings.CODE_TIMEOUT_SECONDS)
        from secondme.infrastructure.services.web_fetcher import _guard

        self.custom_tool_service = CustomToolService(
            self.custom_tools, Crypto(), self.code_runner, McpClient(), is_server=settings.is_server,
            http_hooks={} if settings.allow_private_fetch else {"request": [_guard]})
        self.runtime.code_runner = self.code_runner
        self.runtime.custom_tools = self.custom_tool_service
        self.runtime.link_check_hooks = {} if settings.allow_private_fetch else {"request": [_guard]}
        self.custom_tool_service.reserved_names = {t.name for t in self.runtime.build_tools()}

        async def create_tool(job):  # a tool the brain wrote, saved after the person approved its code
            p = job.payload
            tool = await self.custom_tool_service.create("python", p["name"], p.get("description", ""),
                                                         {"code": p["code"], "parameters": p.get("parameters")})
            return {"tool": tool.name, "id": tool.id}

        self.jobs.register("create_tool", create_tool)

        async def gmail_reply(job):
            p = job.payload
            client = await self.connectors.use("google", p.get("connection", ""))
            sent = await client.gmail_reply(p["message_id"], p["body"])
            await self.audit.record("email_reply_sent", sent.get("to", ""), subject=sent.get("subject", ""))
            return sent

        async def outlook_send(job):
            p = job.payload
            client = await self.connectors.use("microsoft", p.get("connection", ""))
            sent = await client.mail_send(p["to"], p["subject"], p["body"], p.get("cc", ""))
            await self.audit.record("email_sent", f"{p['to']}: {p['subject']}", via="outlook")
            return sent

        async def outlook_reply(job):
            p = job.payload
            client = await self.connectors.use("microsoft", p.get("connection", ""))
            sent = await client.mail_reply(p["message_id"], p["body"])
            await self.audit.record("email_reply_sent", p["message_id"], via="outlook")
            return sent

        async def outlook_event(job):
            p = job.payload
            client = await self.connectors.use("microsoft", p.get("connection", ""))
            event = await client.calendar_create_event(p["summary"], p["start"], p["end"], p.get("description", ""),
                                                       p.get("attendees") or [], online_meeting=bool(p.get("teams")))
            await self.audit.record("calendar_event_created", p["summary"], start=p["start"], via="outlook")
            return event

        for kind, handler in (("gmail_reply", gmail_reply), ("outlook_send", outlook_send),
                              ("outlook_reply", outlook_reply), ("outlook_event", outlook_event)):
            self.jobs.register(kind, handler)
        self.jobs.notifier = self.notifier
        self.runtime.notifier = self.notifier
        self.runtime.audit = self.audit
        self._job_tasks: list = []
        self.identity = IdentityService(
            self.users, self.workspaces, self.memberships, self.tokens, security,
            allow_signup=settings.ALLOW_SIGNUP,
            on_workspace_created=lambda scope: install_starter_kit(self, scope),
        )
        self.identity.audit, self.identity.notifier = self.audit, self.notifier

        # --- CQRS mediator: handlers discovered automatically (like .NET MediatR) ---
        self.mediator = Mediator()
        self.mediator.register_package(
            "secondme.application",
            services={
                ResourceRepository: self.resources,
                SkillRepository: self.skills,
                AgentRepository: self.agents,
                TeamRepository: self.teams,
                ActivityRepository: self.activity_repository,
                MemoryRepository: self.memories,
                MemoryService: self.memory,
                IntegrationService: self.integrations,
                ISettingsStore: self.settings_store,
                IModelProvider: self.models,
                IWebFetcher: self.fetcher,
                ActivityLog: self.activity,
                KnowledgeService: self.knowledge,
                BrainRuntime: self.runtime,
                Builder: self.builder,
                CodeAssistant: self.code_assistant,
                EditorBridge: self.editor_bridge,
                IdentityService: self.identity,
                JobService: self.jobs,
                SemanticIndex: self.semantic,
                EvalCaseRepository: self.eval_cases,
                SkillDiscovery: self.discovery,
                EvalService: self.evals,
                ConnectorService: self.connectors,
                WatchService: self.watches,
                CustomToolService: self.custom_tool_service,
                ICodeRunner: self.code_runner,
                IBackgroundService: self.background,
                ILocationService: self.location,
                IHostRunner: self.host_runner,
                AuditLog: self.audit,
                Notifier: self.notifier,
                NotificationRepository: self.notifications,
                ICertificateInspector: CertificateInspector(),
                IGoogleAppCredentials: self.google_app,
                IModelCatalog: ModelCatalog(self.settings_store),
            },
        )
        self.mediator.add_behavior(LoggingBehavior())
        self.mediator.add_behavior(AuditBehavior(self.audit, self.notifier))  # outside permissions: records denials too
        self.mediator.add_behavior(PermissionBehavior(is_server=settings.is_server))
        self.mediator.add_behavior(ValidationBehavior(self.mediator.validators))
        self.mediator.add_behavior(ProviderErrorBehavior(self.notifier))

    async def startup(self):
        """Migrate the database (starter kits are installed per new personal workspace)."""
        create_schema()
        self.health_tracker.set_healthy("database")
        await self.jobs.fail_interrupted()
        import asyncio

        self._job_tasks = [asyncio.create_task(self.jobs.run_loop(), name=f"jobs-{i}")
                           for i in range(max(1, self.settings.JOB_WORKERS))]
        self._job_tasks.append(asyncio.create_task(self._purge_audit_loop(), name="audit-retention"))
        self._job_tasks.append(asyncio.create_task(self._watch_loop(), name="watches"))
        self._job_tasks.append(asyncio.create_task(self.location.run_loop(), name="location"))
        self.host_runner.start()

    async def _watch_loop(self):
        """Alarms: check every active watch every 2 minutes."""
        import asyncio

        from loguru import logger

        await asyncio.sleep(20)
        while True:
            try:
                await self.watches.check_all()
            except Exception as exc:  # never stop the loop
                logger.warning(f"Watch check failed: {exc}")
            await asyncio.sleep(120)

    async def _purge_audit_loop(self):
        """Audit retention: every 30 minutes drop events older than each workspace's setting (default 3 days)."""
        import asyncio

        from loguru import logger

        while True:
            try:
                removed = await self.audit.purge(system_days=self.settings.AUDIT_SYSTEM_RETENTION_DAYS)
                if removed:
                    logger.info(f"Audit retention: removed {removed} old event(s)")
            except Exception as exc:  # never stop the loop
                logger.warning(f"Audit retention failed: {exc}")
            await asyncio.sleep(1800)

    async def shutdown(self):
        for task in self._job_tasks:
            task.cancel()
        self.host_runner.stop()

    def integration_summary(self) -> dict:
        return {"database": True, "ai": self.models.describe()}
