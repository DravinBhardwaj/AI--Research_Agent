import unittest

from graph.workflow import CompanyResearchWorkflow
from schemas.app_schema import APIType, AppResearch, AuthMethod, Buildability, Evidence
from services.json_storage import JSONStorage


class FakeBrowser:
    async def research(self, company, website):
        return f"company={company};website={website}"


def _make_result(**overrides):
    """Helper to build a valid AppResearch with sensible defaults."""
    defaults = {
        "app_name": "TestApp",
        "website": "https://test.example",
        "category": "CRM",
        "one_line_description": "Test",
        "auth_method": AuthMethod.OAUTH2,
        "self_serve": True,
        "self_serve_reason": "Open",
        "api_surface": APIType.REST,
        "api_summary": "REST",
        "mcp_available": False,
        "mcp_url": None,
        "buildability": Buildability.YES,
        "blocker": None,
        "evidence": [{"title": "Docs", "url": "https://test.example/docs", "notes": "ok"}],
        "confidence": 0.99,
        "processing_time": 0.0,
    }
    defaults.update(overrides)
    return AppResearch.model_validate(defaults)


class TestWorkflowNodes(unittest.IsolatedAsyncioTestCase):
    async def test_browser_node_supports_current_csv_keys(self):
        workflow = CompanyResearchWorkflow.__new__(CompanyResearchWorkflow)
        workflow.browser = FakeBrowser()

        state = {
            "company": {"app": "Acme", "website_hint": "acme.com"},
            "markdown": "",
            "research": None,
            "retry_count": 0,
            "skipped": False,
        }

        updated = await CompanyResearchWorkflow.browser_node(workflow, state)
        self.assertEqual(updated["markdown"], "company=Acme;website=acme.com")

    async def test_browser_node_supports_legacy_keys(self):
        workflow = CompanyResearchWorkflow.__new__(CompanyResearchWorkflow)
        workflow.browser = FakeBrowser()

        state = {
            "company": {"App": "Legacy", "Website": "legacy.com"},
            "markdown": "",
            "research": None,
            "retry_count": 0,
            "skipped": False,
        }

        updated = await CompanyResearchWorkflow.browser_node(workflow, state)
        self.assertEqual(updated["markdown"], "company=Legacy;website=legacy.com")

    def test_retry_router_goes_mcp_checker_when_good(self):
        """When confidence is high, router sends to mcp_checker."""
        workflow = CompanyResearchWorkflow.__new__(CompanyResearchWorkflow)
        result = _make_result(app_name="Good", confidence=0.99)
        state = {"research": result, "retry_count": 0}

        decision = CompanyResearchWorkflow.retry_router(workflow, state)
        self.assertEqual(decision, "mcp_checker")

    def test_retry_router_retries_when_low_confidence(self):
        workflow = CompanyResearchWorkflow.__new__(CompanyResearchWorkflow)
        result = _make_result(app_name="Low", confidence=0.1)
        state = {"research": result, "retry_count": 0}

        decision = CompanyResearchWorkflow.retry_router(workflow, state)
        self.assertEqual(decision, "browser")
        self.assertEqual(state["retry_count"], 1)

    def test_retry_router_goes_human_review_when_max_retries(self):
        """When retries exhausted and confidence still low, route to human_review."""
        workflow = CompanyResearchWorkflow.__new__(CompanyResearchWorkflow)
        result = _make_result(app_name="Stuck", confidence=0.1)
        state = {"research": result, "retry_count": 2}

        decision = CompanyResearchWorkflow.retry_router(workflow, state)
        self.assertEqual(decision, "human_review")
        self.assertEqual(state["retry_count"], 3)

    def test_skip_check_skips_existing_company(self):
        """Skip check should set skipped=True for companies already in results."""
        import tempfile, os, json

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump([{"app_name": "Acme"}], f)
            tmp_path = f.name

        try:
            workflow = CompanyResearchWorkflow.__new__(CompanyResearchWorkflow)
            workflow.storage = JSONStorage(tmp_path)

            state = {
                "company": {"app": "Acme"},
                "skipped": False,
            }

            updated = CompanyResearchWorkflow.skip_check_node(workflow, state)
            self.assertTrue(updated["skipped"])
        finally:
            os.unlink(tmp_path)

    def test_skip_check_does_not_skip_new_company(self):
        """Skip check should set skipped=False for new companies."""
        import tempfile, os, json

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump([], f)
            tmp_path = f.name

        try:
            workflow = CompanyResearchWorkflow.__new__(CompanyResearchWorkflow)
            workflow.storage = JSONStorage(tmp_path)

            state = {
                "company": {"app": "NewCo"},
                "skipped": False,
            }

            updated = CompanyResearchWorkflow.skip_check_node(workflow, state)
            self.assertFalse(updated["skipped"])
        finally:
            os.unlink(tmp_path)


if __name__ == "__main__":
    unittest.main()

