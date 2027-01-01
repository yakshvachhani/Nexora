"""FastAPI application entrypoint for SmartMoney Member 4 Learning Service (port 8003)."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from backend.config import get_settings
from backend.database import SessionLocal, init_db, sync_postgres_sequences
from backend.routes import (
    admin,
    calculators,
    dashboard,
    glossary,
    health,
    learning,
    quiz,
    score,
    simulator,
)
from backend.services.supabase_auth import SupabaseAuthMiddleware
from backend.utils.response import error_response
from database.seed_data import seed_all

settings = get_settings()
BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Ensure tables exist and idempotent seed content is present on startup."""
    init_db()
    with SessionLocal() as db:
        seed_all(db)
    sync_postgres_sequences()
    yield


app = FastAPI(
    title="SmartMoney Learning & Calculation Service (Member 4)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    SupabaseAuthMiddleware,
    settings_getter=get_settings,
    default_role="learner",
    demo_tokens={"demo-token"},
    is_demo_enabled=lambda s: s.demo_auth_mode,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    if isinstance(exc.detail, dict) and "code" in exc.detail:
        return error_response(
            code=str(exc.detail["code"]),
            message=str(exc.detail.get("message", "Request error")),
            status_code=exc.status_code,
        )
    return error_response(
        code="HTTP_ERROR",
        message=str(exc.detail),
        status_code=exc.status_code,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    return error_response(
        code="VALIDATION_ERROR",
        message="Invalid request parameters.",
        status_code=422,
        details=exc.errors(),
    )


# Root /health and prefixed API routes under /api/v1/learning
app.include_router(health.router)
app.include_router(health.router, prefix=settings.api_prefix)
app.include_router(dashboard.router, prefix=settings.api_prefix)
app.include_router(calculators.router, prefix=settings.api_prefix)
app.include_router(simulator.router, prefix=settings.api_prefix)
app.include_router(learning.router, prefix=settings.api_prefix)
app.include_router(glossary.router, prefix=settings.api_prefix)
app.include_router(quiz.router, prefix=settings.api_prefix)
app.include_router(score.router, prefix=settings.api_prefix)
app.include_router(admin.router, prefix=settings.api_prefix)

if FRONTEND_DIR.exists():
    app.mount("/frontend", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")


@app.get("/", include_in_schema=False)
def root_redirect():
    return RedirectResponse(url="/frontend/standalone.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="0.0.0.0", port=settings.service_port, reload=True)
