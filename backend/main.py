"""FastAPI application entry point - GEO Auditor API."""

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession

from audit_history import router as audit_history_router
from audit_persistence import persist_completed_audit
from audit_repository import AuditIdConflictError
from audit_retry import get_audit_retry_secret
from audit_service import run_audit_pipeline
from auth import AuthenticatedUser, get_current_user
from config import settings
from database import get_db_session
from models import (
    AIVisibilityRequest,
    AIVisibilityResponse,
    AuditRequest,
    AuditResponse,
)


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Generative Engine Optimization audit API",
    version=settings.VERSION,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Requested-With"],
)
app.include_router(audit_history_router)


@app.get("/health")
def health() -> dict[str, str]:
    """Sanity check for README setup."""
    return {"status": "ok", "version": settings.VERSION}


@app.post("/api/audit", response_model=AuditResponse)
async def run_audit(
    request: AuditRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    retry_secret: str = Depends(get_audit_retry_secret),
) -> AuditResponse:
    """Run a 4-check deterministic GEO audit on a target business URL."""
    report = await run_audit_pipeline(request)

    try:
        return await persist_completed_audit(
            session,
            user_id=current_user.id,
            report=report,
            retry_secret=retry_secret,
        )
    except AuditIdConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail="Could not assign a unique ID to the completed audit.",
        ) from exc

@app.post("/api/audit/ai-visibility", response_model=AIVisibilityResponse)
async def run_ai_visibility_probe(
    request: AIVisibilityRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Run an experimental live AI visibility probe (Gemini 2.5 Flash)."""
    raise HTTPException(status_code=501, detail="Experimental AI visibility probe ready - wiring logic in M10")
