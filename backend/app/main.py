import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings, validate_runtime_security
from app.database import Base, SessionLocal, engine
from app.logging_config import configure_logging, request_id_ctx
from app.routers import (
    agents,
    analytics,
    assistant,
    auth,
    calendar,
    campaign_reports,
    campaigns,
    content,
    dashboard,
    intelligence,
    optimization,
    reports,
    studio,
    workspace,
)
from app.seed import ensure_default_demo_account

configure_logging()
logger = logging.getLogger("marketmind.api")

OPENAPI_TAGS = [
    {"name": "Authentication", "description": "Registration, JWT + refresh-token login, sessions, and profile management."},
    {"name": "Workspace & Settings", "description": "Multi-workspace switching, team RBAC management, encrypted AI key config, and demo controls."},
    {"name": "Overview Dashboard", "description": "Aggregated KPIs, campaign health, upcoming schedule, and workspace activity feed."},
    {"name": "Campaign Manager", "description": "Workspace-scoped campaign CRUD, daily metric logging, and multi-campaign comparisons."},
    {"name": "Campaign Optimization", "description": "CSV/XLSX ad report upload, KPI calculation, and rule-based optimization diagnostics."},
    {"name": "AI Marketing Studio", "description": "14-section AI marketing strategy generation and conversion to draft campaigns."},
    {"name": "AI Content Studio", "description": "Multi-variant marketing copy generation and content library management."},
    {"name": "Content Calendar", "description": "Local publishing schedule management across channels."},
    {"name": "Audience & Competitor Intelligence", "description": "Audience segmentation, personas, and SWOT-based competitor benchmarking."},
    {"name": "Marketing Analytics", "description": "Full KPI breakdown (CTR, CPC, CPM, CPA, CVR, ROAS, ROI) and CSV export."},
    {"name": "AI Optimization Engine", "description": "Data-backed optimization recommendations with human-in-the-loop approval."},
    {"name": "AI Agent Command Center", "description": "8-agent orchestration pipeline with dependency ordering, background runs, retries, and approval gates."},
    {"name": "Reports", "description": "Snapshot report generation with ReportLab PDF and formula-safe CSV exports."},
    {"name": "Global AI Assistant", "description": "Context-aware marketing copilot grounded in live workspace data."},
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_runtime_security()
    Base.metadata.create_all(bind=engine)
    if settings.DEMO_MODE:
        db = SessionLocal()
        try:
            ensure_default_demo_account(db)
        finally:
            db.close()
    logger.info("Application startup complete (env=%s, demo_mode=%s)", settings.APP_ENV, settings.DEMO_MODE)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="GenAI-Powered Autonomous Digital Marketing Intelligence & Campaign Optimization Platform",
    version=settings.APP_VERSION,
    openapi_tags=OPENAPI_TAGS,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_and_logging_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    token = request_id_ctx.set(req_id)
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception(
            "Unhandled error during request",
            extra={"method": request.method, "path": request.url.path},
        )
        request_id_ctx.reset(token)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error.", "request_id": req_id},
            headers={"X-Request-ID": req_id},
        )

    duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
    response.headers["X-Request-ID"] = req_id
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if request.url.path.startswith("/api/auth"):
        response.headers["Cache-Control"] = "no-store"

    logger.info(
        "%s %s -> %s (%.2f ms)",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
        extra={"method": request.method, "path": request.url.path, "status_code": response.status_code, "duration_ms": duration_ms},
    )
    request_id_ctx.reset(token)
    return response


app.include_router(auth.router)
app.include_router(workspace.router)
app.include_router(dashboard.router)
app.include_router(campaigns.router)
app.include_router(campaign_reports.router)
app.include_router(studio.router)
app.include_router(content.router)
app.include_router(calendar.router)
app.include_router(intelligence.router)
app.include_router(analytics.router)
app.include_router(optimization.router)
app.include_router(agents.router)
app.include_router(reports.router)
app.include_router(assistant.router)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "env": settings.APP_ENV,
        "demo_mode": settings.DEMO_MODE,
        "external_ads_connected": False,
    }
