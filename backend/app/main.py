from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.rate_limit import RateLimitMiddleware
from app.db.session import init_db
from app.routers import (
    analytics,
    assistant,
    auth,
    meetings,
    notifications,
    outputs,
    settings as settings_router,
    tasks,
    workspaces,
)

app_settings = get_settings()
configure_logging(app_settings.log_level)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    app_settings.storage_path
    yield


app = FastAPI(
    title=app_settings.app_name,
    version=app_settings.app_version,
    description="AI-Powered Multimodal Meeting Intelligence and Productivity Platform",
    lifespan=lifespan,
)

app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=app_settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(workspaces.router)
app.include_router(meetings.router)
app.include_router(tasks.router)
app.include_router(outputs.router)
app.include_router(assistant.router)
app.include_router(analytics.router)
app.include_router(notifications.router)
app.include_router(settings_router.router)


@app.get("/")
def read_root():
    return {
        "name": app_settings.app_name,
        "version": app_settings.app_version,
        "status": "running",
    }


@app.get("/health")
@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "gemini_configured": bool(
            app_settings.gemini_api_key and app_settings.gemini_api_key != "your_key_here"
        ),
        "model": app_settings.gemini_model,
    }
