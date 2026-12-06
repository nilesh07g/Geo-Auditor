import unittest
from unittest.mock import AsyncMock, patch

from audit_service import is_positive_finding, run_audit_pipeline
from models import (
    AuditRequest,
    CheckResult,
    Confidence,
    CrawlResult,
    Finding,
    Grade,
    Severity,
)


class SummaryLogicTests(unittest.TestCase):
    def test_negative_finding_is_not_treated_as_strength(self):
        finding = Finding(
            title="Generic marketing copy detected",
            severity=Severity.medium,
            confidence=Confidence.high,
            evidence="This is generic marketing copy",
            why_it_matters="It reduces factual clarity.",
            recommended_fix="Replace the marketing-heavy sentence with factual content.",
            check_id="answer_ready",
        )

        self.assertFalse(is_positive_finding(finding))

    def test_positive_finding_with_no_action_recommendation_is_treated_as_strength(self):
        finding = Finding(
            title="Extractable specific facts detected",
            severity=Severity.low,
            confidence=Confidence.high,
            evidence="We have been operating since 2012.",
            why_it_matters="Specific factual sentences provide extractable content.",
            recommended_fix="No action required. This page contains well-formed factual content.",
            check_id="answer_ready",
        )

        self.assertTrue(is_positive_finding(finding))


class AuditReportConstructionTests(unittest.IsolatedAsyncioTestCase):
    async def test_positive_finding_is_preserved_in_summary_and_strengths(self):
        request = AuditRequest(url="https://example.com")
        positive_finding = Finding(
            title="Specific facts detected",
            severity=Severity.low,
            confidence=Confidence.high,
            evidence="The business has operated since 2012.",
            why_it_matters="Specific facts are easier to extract.",
            recommended_fix="No action required.",
            check_id="answer_ready",
        )
        check_results = [
            CheckResult(
                check_id=check_id,
                check_name=check_id,
                score=0,
                max_score=25,
                weight=25,
                weighted_score=0,
                findings=[positive_finding] if index == 0 else [],
            )
            for index, check_id in enumerate(
                ("crawler_access", "entity_clarity", "structured_data", "answer_ready")
            )
        ]

        with (
            patch(
                "audit_service.crawl_site",
                new_callable=AsyncMock,
                return_value=CrawlResult(target_url=request.url),
            ),
            patch(
                "audit_service.evaluate_crawler_access",
                return_value=check_results[0],
            ),
            patch(
                "audit_service.evaluate_entity_clarity",
                return_value=check_results[1],
            ),
            patch(
                "audit_service.evaluate_structured_data",
                return_value=check_results[2],
            ),
            patch(
                "audit_service.evaluate_answer_ready",
                return_value=check_results[3],
            ),
            patch(
                "audit_service.calculate_weighted_geo_score",
                return_value={"overall_score": 80, "grade": Grade.strong},
            ),
        ):
            report = await run_audit_pipeline(request)

        self.assertIn(
            "Strongest positive signal: Specific facts detected.",
            report.executive_summary,
        )
        self.assertEqual(report.strengths, ["Strong Specific facts detected"])
        self.assertEqual(
            report.aha_line,
            "Strong content observed: Strong Specific facts detected.",
        )


if __name__ == "__main__":
    unittest.main()
