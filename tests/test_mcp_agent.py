import unittest

from agents.mcp_agent import MCPAgent
from schemas.app_schema import APIType, AppResearch, AuthMethod, Buildability


class FakeComposioManager:
    def __init__(self, response=None):
        self.response = response

    def find_mcp_server(self, app_name):
        return self.response


def make_research(**overrides):
    payload = {
        "app_name": "Acme",
        "website": "https://acme.com",
        "category": "CRM",
        "one_line_description": "Acme",
        "auth_method": AuthMethod.OAUTH2,
        "self_serve": True,
        "self_serve_reason": "Open",
        "api_surface": APIType.REST,
        "api_summary": "REST",
        "mcp_available": False,
        "mcp_url": None,
        "buildability": Buildability.YES,
        "blocker": None,
        "evidence": [{"title": "Docs", "url": "https://acme.com/docs", "notes": "ok"}],
        "confidence": 0.95,
        "processing_time": 0.0,
    }
    payload.update(overrides)
    return AppResearch.model_validate(payload)


class TestMCPAgent(unittest.TestCase):
    def test_enrich_from_markdown_url(self):
        agent = MCPAgent(composio_manager=FakeComposioManager(response=None))
        research = make_research()
        enriched = agent.enrich(
            company={"app": "Acme", "website_hint": "acme.com"},
            markdown="MCP docs: https://docs.acme.com/mcp",
            research=research,
        )

        self.assertTrue(enriched.mcp_available)
        self.assertEqual(enriched.mcp_url, "https://docs.acme.com/mcp")

    def test_enrich_from_composio(self):
        agent = MCPAgent(
            composio_manager=FakeComposioManager(
                response={"name": "Acme", "url": "https://acme.com/mcp", "source": "composio"}
            )
        )
        research = make_research()

        enriched = agent.enrich(
            company={"app": "Acme", "website_hint": "acme.com"},
            markdown="No direct MCP URL in markdown",
            research=research,
        )

        self.assertTrue(enriched.mcp_available)
        self.assertEqual(enriched.mcp_url, "https://acme.com/mcp")

    def test_existing_mcp_stays_true(self):
        agent = MCPAgent(composio_manager=FakeComposioManager(response=None))
        research = make_research(mcp_available=True, mcp_url="https://acme.com/mcp")

        enriched = agent.enrich(
            company={"app": "Acme", "website_hint": "acme.com"},
            markdown="",
            research=research,
        )

        self.assertTrue(enriched.mcp_available)
        self.assertEqual(enriched.mcp_url, "https://acme.com/mcp")


class TestMCPChecker(unittest.IsolatedAsyncioTestCase):
    """Tests for the async check_mcp method (separate node)."""

    async def test_check_mcp_from_markdown_url(self):
        """check_mcp should detect MCP from markdown URLs (even without probing)."""
        agent = MCPAgent(composio_manager=FakeComposioManager(response=None))
        research = make_research()

        checked = await agent.check_mcp(
            company={"app": "Acme", "website_hint": "acme.com"},
            markdown="Connect via https://mcp.acme.com/endpoint",
            research=research,
        )

        # MCP evidence found in markdown — should be marked available
        self.assertTrue(checked.mcp_available)
        self.assertIsNotNone(checked.mcp_url)

    async def test_check_mcp_from_composio(self):
        """check_mcp should detect MCP from Composio catalog."""
        agent = MCPAgent(
            composio_manager=FakeComposioManager(
                response={"name": "Acme", "url": "https://acme.com/mcp", "source": "composio"}
            )
        )
        research = make_research()

        checked = await agent.check_mcp(
            company={"app": "Acme", "website_hint": "acme.com"},
            markdown="",
            research=research,
        )

        self.assertTrue(checked.mcp_available)
        self.assertIn("acme", checked.mcp_url.lower())

    async def test_check_mcp_no_mcp_found(self):
        """check_mcp should return mcp_available=False when no evidence exists."""
        agent = MCPAgent(composio_manager=FakeComposioManager(response=None))
        research = make_research()

        checked = await agent.check_mcp(
            company={"app": "NothingHere", "website_hint": ""},
            markdown="Just regular docs, no MCP anywhere.",
            research=research,
        )

        self.assertFalse(checked.mcp_available)
        self.assertIsNone(checked.mcp_url)

    async def test_probe_unreachable_url_returns_none(self):
        """Probing an unreachable URL should return None."""
        agent = MCPAgent(composio_manager=FakeComposioManager(response=None))
        agent.PROBE_TIMEOUT = 2

        result = await agent._probe_urls(["https://definitely-does-not-exist-xyz.invalid/mcp"])
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()

