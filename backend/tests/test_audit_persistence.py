import asyncio
import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from sqlalchemy.exc import SQLAlchemyError

from audit_persistence import persist_completed_audit
from audit_retry import verify_retry_receipt
from models import AuditResponse, Grade


def build_report() -> AuditResponse:
    return AuditResponse(
        url="https://example.com",
        audited_at=datetime(2026, 12, 5, tzinfo=timezone.utc),
        geo_score=82,
        grade=Grade.strong,
        executive_summary="Audit summary",
        aha_line="Audit insight",
        score_breakdown=[],
        check_results=[],
    )


class AuditPersistenceTests(unittest.TestCase):
    def test_successful_save_marks_report_saved(self):
        user_id = uuid4()
        report = build_report()
        save = AsyncMock()
        with patch("audit_persistence.save_audit_record", save):
            result = asyncio.run(
                persist_completed_audit(
                    AsyncMock(),
                    user_id=user_id,
                    report=report,
                    retry_secret="a-test-retry-secret-that-is-long-enough",
                )
            )

        self.assertEqual(result.save_status, "saved")
        self.assertIsNotNone(result.audit_id)
        self.assertIsNone(result.retry_receipt)
        self.assertEqual(save.await_args.kwargs["user_id"], user_id)
        self.assertEqual(save.await_args.kwargs["audit_id"], result.audit_id)

    def test_failed_save_returns_report_and_receipt_without_losing_audit(self):
        user_id = uuid4()
        report = build_report()
        session = AsyncMock()
        with patch(
            "audit_persistence.save_audit_record",
            AsyncMock(side_effect=SQLAlchemyError("database unavailable")),
        ):
            with self.assertLogs("audit_persistence", level="ERROR"):
                result = asyncio.run(
                    persist_completed_audit(
                        session,
                        user_id=user_id,
                        report=report,
                        retry_secret="a-test-retry-secret-that-is-long-enough",
                    )
                )

        self.assertEqual(result.url, report.url)
        self.assertEqual(result.geo_score, report.geo_score)
        self.assertEqual(result.save_status, "save_failed")
        self.assertIsNotNone(result.audit_id)
        self.assertTrue(session.rollback.await_count == 1)
        self.assertTrue(
            verify_retry_receipt(
                result.retry_receipt,
                "a-test-retry-secret-that-is-long-enough",
                user_id=user_id,
                audit_id=result.audit_id,
                report=report,
            )
        )


if __name__ == "__main__":
    unittest.main()
