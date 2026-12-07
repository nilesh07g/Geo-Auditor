"""Persistence outcome handling for completed audits."""

import logging
from uuid import UUID, uuid4

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from audit_repository import AuditIdConflictError, save_audit_record
from audit_retry import create_retry_receipt
from models import AuditResponse


logger = logging.getLogger(__name__)


async def rollback_after_save_failure(session: AsyncSession) -> None:
    try:
        await session.rollback()
    except SQLAlchemyError as exc:
        logger.error(
            "Database rollback failed after an audit save error (%s).",
            type(exc).__name__,
        )


async def persist_completed_audit(
    session: AsyncSession,
    *,
    user_id: UUID,
    report: AuditResponse,
    retry_secret: str,
) -> AuditResponse:
    """Save a completed report, preserving it if the database write fails."""
    audit_id = uuid4()
    try:
        await save_audit_record(
            session,
            user_id=user_id,
            audit_id=audit_id,
            report=report,
        )
    except AuditIdConflictError:
        raise
    except SQLAlchemyError as exc:
        logger.error(
            "Audit completed, but its report could not be saved (%s).",
            type(exc).__name__,
        )
        await rollback_after_save_failure(session)
        retry_receipt = create_retry_receipt(
            retry_secret,
            user_id=user_id,
            audit_id=audit_id,
            report=report,
        )
        return report.model_copy(
            update={
                "audit_id": audit_id,
                "save_status": "save_failed",
                "retry_receipt": retry_receipt,
            }
        )

    return report.model_copy(
        update={
            "audit_id": audit_id,
            "save_status": "saved",
        }
    )
