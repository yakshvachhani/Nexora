"""SmartMoney Member 3 — FastAPI Market Intelligence Service (port 8002)."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from backend.config import get_settings
from backend.database import Base, SessionLocal, engine
from backend.routes import admin, calendar, detective, market, portfolio, watchlist
from backend.utils.envelopes import ok, register_exception_handlers
from backend.utils.formatting import iso_utc, utc_now
from backend.utils.seed import seed_market_database

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    import backend.models  # noqa: F401 — ensure all 20 market_* models are registered
    Base.metadata.create_all(bind=engine)
    if settings.auto_seed_on_startup:
        db = SessionLocal()
        try:
            seed_market_database(db)
        finally:
            db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="SmartMoney — Market Intelligence API (Member 3)",
        description="Market overview, screening, company research, charts, movement detective, watchlists, paper portfolio, journal & economic calendar.",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    prefix = settings.api_prefix.rstrip("/")
    app.include_router(market.router, prefix=prefix)
    app.include_router(detective.router, prefix=prefix)
    app.include_router(watchlist.router, prefix=prefix)
    app.include_router(portfolio.router, prefix=prefix)
    app.include_router(calendar.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)

    @app.get("/health", tags=["Health"])
    async def health():
        return ok(
            {
                "service": "member3-market",
                "status": "healthy",
                "version": "1.0.0",
                "provider_mode": settings.market_data_provider,
                "timestamp": iso_utc(utc_now()),
            },
            "Market Intelligence service is healthy",
        )

    @app.get("/", include_in_schema=False)
    async def root():
        return RedirectResponse(url="/frontend/standalone.html")

    if FRONTEND_DIR.exists():
        app.mount("/frontend", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

    return app


app = create_app()
