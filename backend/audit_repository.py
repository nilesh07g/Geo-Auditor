"""Database operations for user-owned audit reports."""

from uuid import UUID
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from db_models import AuditRecord
from models import AuditResponse


class AuditIdConflictError(Exception):
    """Raised when an audit ID is already bound to different report data."""


def serialize_audit_report(report: AuditResponse) -> dict[str, Any]:
    return report.model_dump(
        mode="json",
        exclude={"audit_id", "save_status", "retry_receipt"},
    )


async def save_audit_record(
    session: AsyncSession,
    *,
    user_id: UUID,
    audit_id: UUID,
    report: AuditResponse,
) -> AuditRecord:
    """Insert a report once, treating an identical retry as idempotent."""
    report_data = serialize_audit_report(report)
    statement = (
        insert(AuditRecord)
        .values(
            id=audit_id,
            user_id=user_id,
            target_url=report.url,
            business_name=report.business_name,
            geo_score=report.geo_score,
            grade=report.grade.value,
            audited_at=report.audited_at,
            report=report_data,
        )
        .on_conflict_do_nothing(index_elements=[AuditRecord.id])
    )
    await session.execute(statement)
    await session.commit()

    record = await get_user_audit(session, user_id=user_id, audit_id=audit_id)
    if record is None or record.report != report_data:
        raise AuditIdConflictError("Audit ID is already associated with another report.")
    return record


async def list_user_audits(
    session: AsyncSession,
    *,
    user_id: UUID,
    offset: int,
    limit: int,
) -> tuple[list[AuditRecord], bool]:
    statement = (
        select(AuditRecord)
        .where(AuditRecord.user_id == user_id)
        .order_by(AuditRecord.audited_at.desc(), AuditRecord.id.desc())
        .offset(offset)
        .limit(limit + 1)
    )
    result = await session.execute(statement)
    records = list(result.scalars().all())
    return records[:limit], len(records) > limit


async def get_user_audit(
    session: AsyncSession,
    *,
    user_id: UUID,
    audit_id: UUID,
) -> AuditRecord | None:
    statement = select(AuditRecord).where(
        AuditRecord.id == audit_id,
        AuditRecord.user_id == user_id,
    )
    result = await session.execute(statement)
    return result.scalar_one_or_none()


async def delete_user_audit(
    session: AsyncSession,
    *,
    user_id: UUID,
    audit_id: UUID,
) -> bool:
    """Permanently delete an audit only when it belongs to the given user."""
    statement = delete(AuditRecord).where(
        AuditRecord.id == audit_id,
        AuditRecord.user_id == user_id,
    )
    result = await session.execute(statement)
    await session.commit()
    return result.rowcount > 0
