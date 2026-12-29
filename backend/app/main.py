from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.routers import (
    agents,
    analytics,
    assistant,
    auth,
    calendar,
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


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_default_demo_account(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="GenAI-Powered Autonomous Digital Marketing Intelligence & Campaign Optimization Platform",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(workspace.router)
app.include_router(dashboard.router)
app.include_router(campaigns.router)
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
        "external_ads_connected": False,
    }
