"""Health check endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.config import Settings, get_settings
from backend.database import get_db
from backend.utils.response import success_response

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    """Verify service and database readiness."""
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return success_response(
        data={
            "status": "ok" if db_ok else "degraded",
            "service": settings.service_name,
            "port": settings.service_port,
            "database_connected": db_ok,
            "database_driver": (
                "sqlite-dev"
                if settings.is_sqlite
                else ("postgresql" if settings.is_postgres else "mysql")
            ),
            "supabase_auth_configured": bool(settings.effective_supabase_jwks_url),
        },
        message="Learning service healthy" if db_ok else "Database connectivity issue",
    )
