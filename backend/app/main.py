import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from app.api.routes.facebook import router as facebook_router
from app.api.routes.captions import router as captions_router
from app.api.routes.health import router as health_router
from app.api.routes.media import router as media_router
from app.api.routes.schedule import router as schedule_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.init_db import init_db
from app.services.autopilot import autopilot_loop, get_autopilot_settings
from app.services.media import media_watch_manager


settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    media_watch_manager.start()
    autopilot_loop.bind_loop()
    from app.db.session import SessionLocal
    with SessionLocal() as db:
        if get_autopilot_settings(db).enabled:
            autopilot_loop.start()
            logger.info("AutoPilot loop started")
    logger.info("%s %s started", settings.app_name, settings.app_version)
    yield
    autopilot_loop.stop()
    media_watch_manager.stop()
    logger.info("%s stopped", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Facebook Page, local media queue, and AI caption foundation.",
    debug=settings.debug,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


AUTH_EXEMPT_PATHS = {"/health", "/auth/facebook/callback"}


@app.middleware("http")
async def dashboard_password_guard(request: Request, call_next):
    """Protect everything with HTTP Basic auth when a password is set.

    This is what makes remote/VPS deployment safe: without the password,
    neither the dashboard nor any API endpoint responds. The browser
    remembers the credentials after the first prompt. /health stays open
    for uptime monitors and the Facebook OAuth callback must be reachable
    by the redirect from facebook.com.
    """
    import base64
    import secrets as _secrets

    password = settings.dashboard_password
    if not password or request.url.path in AUTH_EXEMPT_PATHS:
        return await call_next(request)

    header = request.headers.get("authorization", "")
    if header.lower().startswith("basic "):
        try:
            decoded = base64.b64decode(header[6:]).decode("utf-8")
            _, _, supplied = decoded.partition(":")
        except Exception:
            supplied = ""
        if _secrets.compare_digest(supplied, password):
            return await call_next(request)

    return Response(
        status_code=401,
        headers={"WWW-Authenticate": 'Basic realm="AutoPost Studio"'},
        content="Authentication required.",
    )


@app.middleware("http")
async def trusted_host_guard(request: Request, call_next):
    """Reject requests whose Host header is not a known local name.

    This is the primary defence against DNS-rebinding attacks on an
    unauthenticated localhost API: a malicious site can point its own
    domain at 127.0.0.1, but it cannot forge the Host header.
    """
    host = (request.headers.get("host") or "").split(":")[0].lower()
    if host not in settings.allowed_host_names:
        return JSONResponse(
            status_code=403,
            content={"detail": "Host not allowed."},
        )
    return await call_next(request)


@app.middleware("http")
async def request_logging(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Unhandled request error | id=%s | %s %s", request_id, request.method, request.url.path)
        raise

    duration_ms = round((time.perf_counter() - started) * 1000)
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "%s %s | status=%s | duration_ms=%s | id=%s",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
        request_id,
    )
    return response


app.include_router(health_router)
app.include_router(facebook_router)
app.include_router(media_router)
app.include_router(captions_router)
app.include_router(schedule_router)

# ---------------------------------------------------------------------------
# Single-port mode: if the dashboard has been built (frontend/dist exists),
# serve it directly from this server so a deployment needs only port 8000.
# Unknown non-API paths fall back to index.html for client-side routing.
# ---------------------------------------------------------------------------
from pathlib import Path as _Path

from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException


class _SPAStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope):
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code == 404:
                return await super().get_response("index.html", scope)
            raise


_dist = _Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if _dist.is_dir():
    app.mount("/", _SPAStaticFiles(directory=str(_dist), html=True), name="dashboard")
    logger.info("Serving built dashboard from %s", _dist)
