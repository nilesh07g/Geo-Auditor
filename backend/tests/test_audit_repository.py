import asyncio
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

from sqlalchemy.dialects import postgresql

from audit_repository import (
    AuditIdConflictError,
    delete_user_audit,
    get_user_audit,
    list_user_audits,
    save_audit_record,
)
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


def compiled_statement(call) -> tuple[str, dict]:
    statement = call.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    return str(compiled), compiled.params


class AuditRepositoryTests(unittest.TestCase):
    def test_delete_query_requires_both_owner_and_audit_id(self):
        user_id = uuid4()
        audit_id = uuid4()
        session = SimpleNamespace(
            execute=AsyncMock(return_value=Mock(rowcount=1)),
            commit=AsyncMock(),
        )

        deleted = asyncio.run(
            delete_user_audit(session, user_id=user_id, audit_id=audit_id)
        )

        sql, params = compiled_statement(session.execute.await_args)
        self.assertTrue(deleted)
        self.assertIn("audits.user_id =", sql)
        self.assertIn("audits.id =", sql)
        self.assertIn(user_id, params.values())
        self.assertIn(audit_id, params.values())
        session.commit.assert_awaited_once()

    def test_delete_returns_false_when_user_does_not_own_audit(self):
        session = SimpleNamespace(
            execute=AsyncMock(return_value=Mock(rowcount=0)),
            commit=AsyncMock(),
        )

        deleted = asyncio.run(
            delete_user_audit(session, user_id=uuid4(), audit_id=uuid4())
        )

        self.assertFalse(deleted)

    def test_list_query_is_user_scoped_and_paginates_with_has_more(self):
        user_id = uuid4()
        result = Mock()
        result.scalars.return_value.all.return_value = ["first", "second"]
        session = SimpleNamespace(execute=AsyncMock(return_value=result))

        records, has_more = asyncio.run(
            list_user_audits(session, user_id=user_id, offset=10, limit=1)
        )

        sql, params = compiled_statement(session.execute.await_args)
        self.assertEqual(records, ["first"])
        self.assertTrue(has_more)
        self.assertIn("audits.user_id =", sql)
        self.assertIn(user_id, params.values())
        self.assertIn("LIMIT", sql)
        self.assertIn("OFFSET", sql)

    def test_detail_query_filters_by_both_owner_and_audit_id(self):
        user_id = uuid4()
        audit_id = uuid4()
        result = Mock()
        result.scalar_one_or_none.return_value = None
        session = SimpleNamespace(execute=AsyncMock(return_value=result))

        record = asyncio.run(
            get_user_audit(session, user_id=user_id, audit_id=audit_id)
        )

        sql, params = compiled_statement(session.execute.await_args)
        self.assertIsNone(record)
        self.assertIn("audits.user_id =", sql)
        self.assertIn("audits.id =", sql)
        self.assertIn(user_id, params.values())
        self.assertIn(audit_id, params.values())

    def test_save_is_owner_scoped_and_duplicate_id_is_idempotent(self):
        user_id = uuid4()
        audit_id = uuid4()
        report = build_report()
        stored_record = SimpleNamespace(
            report=report.model_dump(
                mode="json",
                exclude={"audit_id", "save_status", "retry_receipt"},
            )
        )
        insert_result = Mock()
        select_result = Mock()
        select_result.scalar_one_or_none.return_value = stored_record
        session = SimpleNamespace(
            execute=AsyncMock(side_effect=[insert_result, select_result]),
            commit=AsyncMock(),
        )

        saved = asyncio.run(
            save_audit_record(
                session,
                user_id=user_id,
                audit_id=audit_id,
                report=report,
            )
        )

        insert_sql, insert_params = compiled_statement(
            SimpleNamespace(args=(session.execute.await_args_list[0].args[0],))
        )
        self.assertIs(saved, stored_record)
        self.assertEqual(session.commit.await_count, 1)
        self.assertIn("ON CONFLICT", insert_sql)
        self.assertIn(user_id, insert_params.values())
        self.assertIn(audit_id, insert_params.values())

    def test_save_rejects_reuse_of_id_for_different_report(self):
        report = build_report()
        other_record = SimpleNamespace(report={"url": "https://different.example"})
        session = SimpleNamespace(
            execute=AsyncMock(
                side_effect=[
                    Mock(),
                    Mock(scalar_one_or_none=Mock(return_value=other_record)),
                ]
            ),
            commit=AsyncMock(),
        )

        with self.assertRaises(AuditIdConflictError):
            asyncio.run(
                save_audit_record(
                    session,
                    user_id=uuid4(),
                    audit_id=uuid4(),
                    report=report,
                )
            )


if __name__ == "__main__":
    unittest.main()
