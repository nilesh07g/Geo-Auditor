import asyncio
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

import main
from auth import AuthenticatedUser


class AuditExecutionFailureTests(unittest.TestCase):
    def test_pipeline_failure_returns_server_error_without_saving_report(self):
        asyncio.run(self._assert_pipeline_failure_is_not_saved())

    async def _assert_pipeline_failure_is_not_saved(self):
        user = AuthenticatedUser(id=uuid4(), claims={})
        session = AsyncMock()

        async def override_session():
            yield session

        previous_overrides = main.app.dependency_overrides.copy()
        main.app.dependency_overrides[main.get_current_user] = lambda: user
        main.app.dependency_overrides[main.get_db_session] = override_session
        main.app.dependency_overrides[main.get_audit_retry_secret] = lambda: (
            "audit-failure-test-secret-that-is-long-enough"
        )

        try:
            async with AsyncClient(
                transport=ASGITransport(app=main.app, raise_app_exceptions=False),
                base_url="http://test",
            ) as client:
                with (
                    patch(
                        "main.run_audit_pipeline",
                        new=AsyncMock(side_effect=RuntimeError("crawl failed")),
                    ) as run_pipeline,
                    patch("main.persist_completed_audit", new=AsyncMock()) as persist,
                ):
                    response = await client.post(
                        "/api/audit",
                        json={"url": "https://example.com"},
                    )

                    self.assertEqual(response.status_code, 500)
                    run_pipeline.assert_awaited_once()
                    persist.assert_not_awaited()
        finally:
            main.app.dependency_overrides.clear()
            main.app.dependency_overrides.update(previous_overrides)


if __name__ == "__main__":
    unittest.main()
