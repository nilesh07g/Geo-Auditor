"""Protected API routes for saved audit history."""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from audit_repository import (
    AuditIdConflictError,
    delete_user_audit,
    get_user_audit,
    list_user_audits,
    save_audit_record,
)
from audit_retry import create_retry_receipt, get_audit_retry_secret, verify_retry_receipt
from audit_persistence import rollback_after_save_failure
from auth import AuthenticatedUser, get_current_user
from database import get_db_session
from db_models import AuditRecord
from models import (
    AuditHistoryItem,
    AuditHistoryResponse,
    AuditResponse,
    AuditSaveRetryRequest,
)


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/audits", tags=["audit history"])


def _saved_report(record: AuditRecord) -> AuditResponse:
    report = AuditResponse.model_validate(record.report)
    return report.model_copy(
        update={
            "audit_id": record.id,
            "save_status": "saved",
            "retry_receipt": None,
        }
    )


@router.get("", response_model=AuditHistoryResponse)
async def list_audit_history(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> AuditHistoryResponse:
    records, has_more = await list_user_audits(
        session,
        user_id=current_user.id,
        offset=offset,
        limit=limit,
    )
    return AuditHistoryResponse(
        items=[
            AuditHistoryItem(
                audit_id=record.id,
                url=record.target_url,
                business_name=record.business_name,
                geo_score=record.geo_score,
                grade=record.grade,
                audited_at=record.audited_at,
            )
            for record in records
        ],
        limit=limit,
        offset=offset,
        has_more=has_more,
    )


@router.get("/{audit_id}", response_model=AuditResponse)
async def get_audit_history_item(
    audit_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> AuditResponse:
    record = await get_user_audit(
        session,
        user_id=current_user.id,
        audit_id=audit_id,
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audit report not found.",
        )
    return _saved_report(record)


@router.delete(
    "/{audit_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def delete_audit_history_item(
    audit_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    deleted = await delete_user_audit(
        session,
        user_id=current_user.id,
        audit_id=audit_id,
    )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audit report not found.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{audit_id}/retry-save", response_model=AuditResponse)
async def retry_save_audit(
    audit_id: UUID,
    request: AuditSaveRetryRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    retry_secret: str = Depends(get_audit_retry_secret),
) -> AuditResponse:
    if request.report.audit_id != audit_id or not verify_retry_receipt(
        request.retry_receipt,
        retry_secret,
        user_id=current_user.id,
        audit_id=audit_id,
        report=request.report,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The audit-save retry receipt is invalid or expired.",
        )

    try:
        await save_audit_record(
            session,
            user_id=current_user.id,
            audit_id=audit_id,
            report=request.report,
        )
    except AuditIdConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This audit ID is already associated with different report data.",
        ) from exc
    except SQLAlchemyError as exc:
        logger.error("Could not save the audit report on retry (%s).", type(exc).__name__)
        await rollback_after_save_failure(session)
        next_receipt = create_retry_receipt(
            retry_secret,
            user_id=current_user.id,
            audit_id=audit_id,
            report=request.report,
        )
        return request.report.model_copy(
            update={
                "audit_id": audit_id,
                "save_status": "save_failed",
                "retry_receipt": next_receipt,
            }
        )

    return request.report.model_copy(
        update={
            "audit_id": audit_id,
            "save_status": "saved",
            "retry_receipt": None,
        }
    )
