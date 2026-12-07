"""Short-lived HMAC receipts for retrying audit persistence without recrawling."""

import base64
import hashlib
import hmac
import json
import time
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status

from audit_repository import serialize_audit_report
from config import settings
from models import AuditResponse


MIN_SECRET_BYTES = 32
RETRY_RECEIPT_TTL_SECONDS = 900
RETRY_RECEIPT_PURPOSE = "audit-save-retry"


def get_audit_retry_secret() -> str:
    secret = settings.AUDIT_RETRY_SECRET
    if len(secret.encode("utf-8")) < MIN_SECRET_BYTES:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Audit-save retry signing is not configured.",
        )
    return secret


def _encode_segment(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _decode_segment(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _report_digest(report: AuditResponse) -> str:
    serialized = json.dumps(
        serialize_audit_report(report),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


def create_retry_receipt(
    secret: str,
    *,
    user_id: UUID,
    audit_id: UUID,
    report: AuditResponse,
    now: int | None = None,
) -> str:
    issued_at = int(time.time()) if now is None else now
    payload: dict[str, Any] = {
        "purpose": RETRY_RECEIPT_PURPOSE,
        "sub": str(user_id),
        "audit_id": str(audit_id),
        "report_sha256": _report_digest(report),
        "exp": issued_at + RETRY_RECEIPT_TTL_SECONDS,
    }
    payload_segment = _encode_segment(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )
    signature = hmac.new(
        secret.encode("utf-8"),
        payload_segment.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{payload_segment}.{_encode_segment(signature)}"


def verify_retry_receipt(
    receipt: str,
    secret: str,
    *,
    user_id: UUID,
    audit_id: UUID,
    report: AuditResponse,
    now: int | None = None,
) -> bool:
    try:
        payload_segment, signature_segment = receipt.split(".", 1)
        if not payload_segment.isascii() or not signature_segment.isascii():
            return False
        signature = _decode_segment(signature_segment)
        payload = json.loads(_decode_segment(payload_segment))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return False

    expected_signature = hmac.new(
        secret.encode("utf-8"),
        payload_segment.encode("ascii"),
        hashlib.sha256,
    ).digest()
    if not hmac.compare_digest(signature, expected_signature):
        return False
    if not isinstance(payload, dict):
        return False

    current_time = int(time.time()) if now is None else now
    expires_at = payload.get("exp")
    return (
        payload.get("purpose") == RETRY_RECEIPT_PURPOSE
        and payload.get("sub") == str(user_id)
        and payload.get("audit_id") == str(audit_id)
        and payload.get("report_sha256") == _report_digest(report)
        and type(expires_at) is int
        and expires_at > current_time
    )
