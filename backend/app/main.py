import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import engine, init_db
from app.routers import ai, interview, jobs, me, practice, resume, tracker

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("jobpilot")
settings = get_settings()

app = FastAPI(title="My Job Pilot API", version="0.1.0",
              docs_url=None if settings.is_production else "/docs", redoc_url=None, openapi_url=None if settings.is_production else "/openapi.json")

app.add_middleware(CORSMiddleware, allow_origins=settings.origins, allow_credentials=False,
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type", "X-Dev-User"])


@app.on_event("startup")
def _startup() -> None:
    if settings.auto_create_tables:
        init_db()
    if settings.auth_mode == "dev":
        log.warning("AUTH_MODE=dev: sign-in is NOT verified. Use only on your own computer.")


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if request.url.path.startswith("/api"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("Unhandled error on %s %s", request.method, request.url.path)  # no request bodies are logged
    return JSONResponse({"detail": "Something went wrong on our side. Please try again."}, status_code=500)


@app.get("/api/health")
def health():
    status = "ok"
    database_available = True
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        log.warning("Database health check failed (%s)", type(exc).__name__)
        status = "unavailable"
        database_available = False

    body = {"status": status, "database_available": database_available,
            "auth_mode": settings.auth_mode, "ai_configured": bool(settings.gemini_api_key),
            "adzuna_configured": bool(settings.adzuna_app_id and settings.adzuna_app_key)}
    return JSONResponse(status_code=200 if database_available else 503, content=body)


for r in (jobs.router, tracker.router, resume.router, practice.router, interview.router, ai.router, me.router):
    app.include_router(r)
