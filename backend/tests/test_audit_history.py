import asyncio
import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from audit_history import (
    delete_audit_history_item,
    get_audit_history_item,
    list_audit_history,
    retry_save_audit,
)
from audit_retry import create_retry_receipt, verify_retry_receipt
from auth import AuthenticatedUser
from models import AuditResponse, AuditSaveRetryRequest, Grade


SECRET = "audit-history-test-secret-with-at-least-32-bytes"


def build_failed_report(audit_id):
    return AuditResponse(
        url="https://example.com",
        audited_at=datetime(2026, 12, 5, tzinfo=timezone.utc),
        geo_score=82,
        grade=Grade.strong,
        executive_summary="Audit summary",
        aha_line="Audit insight",
        score_breakdown=[],
        check_results=[],
        audit_id=audit_id,
        save_status="save_failed",
        retry_receipt="temporary",
    )


class AuditSaveRetryRouteTests(unittest.TestCase):
    def setUp(self):
        self.user = AuthenticatedUser(id=uuid4(), claims={})
        self.audit_id = uuid4()
        self.report = build_failed_report(self.audit_id)
        self.receipt = create_retry_receipt(
            SECRET,
            user_id=self.user.id,
            audit_id=self.audit_id,
            report=self.report,
        )
        self.request = AuditSaveRetryRequest(
            report=self.report,
            retry_receipt=self.receipt,
        )
        self.session = AsyncMock()

    def test_valid_retry_saves_same_report_without_running_audit(self):
        save = AsyncMock()
        with patch("audit_history.save_audit_record", save):
            result = asyncio.run(
                retry_save_audit(
                    self.audit_id,
                    self.request,
                    self.user,
                    self.session,
                    SECRET,
                )
            )

        self.assertEqual(result.save_status, "saved")
        self.assertEqual(result.audit_id, self.audit_id)
        self.assertIsNone(result.retry_receipt)
        self.assertEqual(save.await_count, 1)

    def test_invalid_receipt_does_not_attempt_database_save(self):
        invalid_request = self.request.model_copy(
            update={"retry_receipt": "invalid"}
        )
        save = AsyncMock()

        with patch("audit_history.save_audit_record", save):
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(
                    retry_save_audit(
                        self.audit_id,
                        invalid_request,
                        self.user,
                        self.session,
                        SECRET,
                    )
                )

        self.assertEqual(raised.exception.status_code, 400)
        self.assertEqual(save.await_count, 0)

    def test_failed_retry_keeps_report_and_issues_a_fresh_receipt(self):
        save = AsyncMock(side_effect=SQLAlchemyError("database unavailable"))
        with patch("audit_history.save_audit_record", save):
            with self.assertLogs("audit_history", level="ERROR"):
                result = asyncio.run(
                    retry_save_audit(
                        self.audit_id,
                        self.request,
                        self.user,
                        self.session,
                        SECRET,
                    )
                )

        self.assertEqual(result.save_status, "save_failed")
        self.assertEqual(result.url, self.report.url)
        self.assertEqual(self.session.rollback.await_count, 1)
        self.assertTrue(
            verify_retry_receipt(
                result.retry_receipt,
                SECRET,
                user_id=self.user.id,
                audit_id=self.audit_id,
                report=self.report,
            )
        )


class AuditHistoryOwnershipTests(unittest.TestCase):
    def test_delete_uses_verified_user_id_and_returns_no_content(self):
        user = AuthenticatedUser(id=uuid4(), claims={})
        audit_id = uuid4()
        session = AsyncMock()
        with patch(
            "audit_history.delete_user_audit",
            AsyncMock(return_value=True),
        ) as delete_record:
            response = asyncio.run(
                delete_audit_history_item(
                    audit_id=audit_id,
                    current_user=user,
                    session=session,
                )
            )

        self.assertEqual(response.status_code, 204)
        self.assertEqual(delete_record.await_args.kwargs["user_id"], user.id)
        self.assertEqual(delete_record.await_args.kwargs["audit_id"], audit_id)

    def test_delete_returns_not_found_for_other_users_audit(self):
        user = AuthenticatedUser(id=uuid4(), claims={})
        session = AsyncMock()
        with patch(
            "audit_history.delete_user_audit",
            AsyncMock(return_value=False),
        ):
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(
                    delete_audit_history_item(
                        audit_id=uuid4(),
                        current_user=user,
                        session=session,
                    )
                )

        self.assertEqual(raised.exception.status_code, 404)

    def test_list_passes_verified_user_id_to_repository(self):
        user = AuthenticatedUser(id=uuid4(), claims={})
        session = AsyncMock()
        with patch(
            "audit_history.list_user_audits",
            AsyncMock(return_value=([], False)),
        ) as list_records:
            response = asyncio.run(
                list_audit_history(
                    limit=20,
                    offset=0,
                    current_user=user,
                    session=session,
                )
            )

        self.assertEqual(response.items, [])
        self.assertEqual(list_records.await_args.kwargs["user_id"], user.id)

    def test_other_users_audit_is_returned_as_not_found(self):
        user = AuthenticatedUser(id=uuid4(), claims={})
        audit_id = uuid4()
        session = AsyncMock()
        with patch(
            "audit_history.get_user_audit",
            AsyncMock(return_value=None),
        ) as find_record:
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(
                    get_audit_history_item(
                        audit_id=audit_id,
                        current_user=user,
                        session=session,
                    )
                )

        self.assertEqual(raised.exception.status_code, 404)
        self.assertEqual(find_record.await_args.kwargs["user_id"], user.id)
        self.assertEqual(find_record.await_args.kwargs["audit_id"], audit_id)


if __name__ == "__main__":
    unittest.main()
