import unittest
from datetime import datetime, timezone
from uuid import uuid4
from unittest.mock import patch

from fastapi import HTTPException

from audit_retry import (
    RETRY_RECEIPT_TTL_SECONDS,
    create_retry_receipt,
    get_audit_retry_secret,
    verify_retry_receipt,
)
from config import settings
from models import AuditResponse, Grade


class AuditRetryReceiptTests(unittest.TestCase):
    def setUp(self):
        self.user_id = uuid4()
        self.audit_id = uuid4()
        self.secret = "local-test-receipt-secret-with-more-than-32-bytes"
        self.report = AuditResponse(
            url="https://example.com",
            audited_at=datetime(2026, 12, 5, tzinfo=timezone.utc),
            geo_score=82,
            grade=Grade.strong,
            executive_summary="Audit summary",
            aha_line="Audit insight",
            score_breakdown=[],
            check_results=[],
        )

    def test_receipt_is_bound_to_user_audit_and_report_until_expiry(self):
        receipt = create_retry_receipt(
            self.secret,
            user_id=self.user_id,
            audit_id=self.audit_id,
            report=self.report,
            now=1000,
        )

        self.assertTrue(
            verify_retry_receipt(
                receipt,
                self.secret,
                user_id=self.user_id,
                audit_id=self.audit_id,
                report=self.report,
                now=1000 + RETRY_RECEIPT_TTL_SECONDS - 1,
            )
        )
        self.assertFalse(
            verify_retry_receipt(
                receipt,
                self.secret,
                user_id=self.user_id,
                audit_id=self.audit_id,
                report=self.report,
                now=1000 + RETRY_RECEIPT_TTL_SECONDS,
            )
        )

    def test_receipt_rejects_modified_report_or_different_owner(self):
        receipt = create_retry_receipt(
            self.secret,
            user_id=self.user_id,
            audit_id=self.audit_id,
            report=self.report,
            now=1000,
        )

        self.assertFalse(
            verify_retry_receipt(
                receipt,
                self.secret,
                user_id=uuid4(),
                audit_id=self.audit_id,
                report=self.report,
                now=1001,
            )
        )
        self.assertFalse(
            verify_retry_receipt(
                receipt,
                self.secret,
                user_id=self.user_id,
                audit_id=self.audit_id,
                report=self.report.model_copy(update={"executive_summary": "changed"}),
                now=1001,
            )
        )

    def test_invalid_receipt_is_rejected(self):
        self.assertFalse(
            verify_retry_receipt(
                "not-a-receipt",
                self.secret,
                user_id=self.user_id,
                audit_id=self.audit_id,
                report=self.report,
            )
        )

    def test_retry_signing_requires_a_long_random_secret(self):
        with patch.object(settings, "AUDIT_RETRY_SECRET", "short"):
            with self.assertRaises(HTTPException) as raised:
                get_audit_retry_secret()

        self.assertEqual(raised.exception.status_code, 503)
