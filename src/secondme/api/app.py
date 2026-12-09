"""FastAPI application factory.

Wires together the middleware stack, automatic route/websocket discovery,
and the service container lifecycle (startup/shutdown).
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from corewishlib.middlewares import MiddlewareStack
from corewishlib.routing import register_routes, register_websockets
from corewishlib.tracing import TracingConfig, TracingMiddleware, setup_tracing

from secondme.api.auth import AuthMiddleware
from secondme.infrastructure.bootstrap.container import ServiceContainer
from secondme.infrastructure.config.settings import settings
from secondme.infrastructure.logging.setup import cleanup_logging, configure_logging

STATIC_DIR = Path(__file__).resolve().parent.parent / "web" / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle: configure logging, start/stop the service container."""
    if settings.ENABLE_TRACING:
        # Initialise OpenTelemetry before the first request is served.
        setup_tracing(TracingConfig(
            service_name=settings.APP_NAME,
            service_version=settings.APP_VERSION,
            otlp_endpoint=settings.OTLP_ENDPOINT,
        ))
    configure_logging(settings)
    container = ServiceContainer(settings)
    await container.startup()
    # Routes access services through request.app.state.container.
    app.state.container = container
    yield
    await container.shutdown()
    cleanup_logging()


def create_app() -> FastAPI:
    """Build the FastAPI app with middlewares and auto-registered routes."""
    app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION, lifespan=lifespan)

    # Standard middleware stack. Request-id is outermost so every response
    # (including errors and /health) carries an X-Request-ID header.
    MiddlewareStack.apply(
        app,
        request_id=True,
        health=True,
        health_path="/health",
        service_name=settings.APP_NAME,
        service_version=settings.APP_VERSION,
        logging=True,
        log_excluded_paths=["/health"],
        exception_handler=True,
        debug=settings.DEBUG,
        cors=True,
        cors_origins=settings.cors_origins,
        # Credentials must never be combined with a wildcard origin.
        cors_allow_credentials=settings.cors_origins != ["*"],
        rate_limit=True,
        rate_limit_rpm=settings.RATE_LIMIT_RPM,
        compression=True,
        compression_min_size=512,
        # nosniff / frame-deny / no-referrer on every response.
        security_headers=True,
    )

    # Sign-in + workspace scope for every /api/v1 request (see api/auth.py).
    app.add_middleware(AuthMiddleware, prefix=settings.API_PREFIX)

    if settings.ENABLE_TRACING:
        # Adds a span per request and an X-Trace-Id response header.
        app.add_middleware(TracingMiddleware, tracer_name=settings.APP_NAME)

    # Every module in api/routes exposing a `router` attribute is registered
    # automatically; api/websockets modules expose `register(app)` instead.
    # strict=True: a route module that fails to import stops startup instead
    # of silently dropping its endpoints.
    register_routes(app, "secondme.api.routes", prefix=settings.API_PREFIX, strict=True)
    register_websockets(app, "secondme.api.websockets", strict=True)

    # The single-page UI (plain HTML/JS, no build step) is served by the same app.
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    async def index():
        # ?v=<mtime> on the assets: the desktop webview never shows a stale UI after an update.
        version = int(max((STATIC_DIR / name).stat().st_mtime for name in ("app.js", "styles.css")))
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        html = html.replace("/static/app.js", f"/static/app.js?v={version}").replace(
            "/static/styles.css", f"/static/styles.css?v={version}")
        return HTMLResponse(html, headers={"Cache-Control": "no-cache"})

    return app
