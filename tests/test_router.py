import unittest

from graph.router import should_retry
from schemas.app_schema import APIType, AppResearch, AuthMethod, Buildability, Evidence


def make_research(**overrides):
    data = {
        "app_name": "Demo",
        "website": "https://demo.example",
        "category": "CRM",
        "one_line_description": "Demo app",
        "auth_method": AuthMethod.OAUTH2,
        "self_serve": True,
        "self_serve_reason": "Signup available",
        "api_surface": APIType.REST,
        "api_summary": "REST API",
        "mcp_available": False,
        "mcp_url": None,
        "buildability": Buildability.YES,
        "blocker": None,
        "evidence": [
            Evidence(title="Docs", url="https://demo.example/docs", notes="auth")
        ],
        "confidence": 0.99,
        "processing_time": 0.0,
    }
    data.update(overrides)
    return AppResearch.model_validate(data)


class TestRetryRouter(unittest.TestCase):
    def test_no_retry_when_confident_and_complete(self):
        result = make_research()
        self.assertFalse(should_retry(result))

    def test_retry_for_low_confidence(self):
        result = make_research(confidence=0.2)
        self.assertTrue(should_retry(result))

    def test_retry_for_unknown_auth(self):
        result = make_research(auth_method=AuthMethod.UNKNOWN)
        self.assertTrue(should_retry(result))

    def test_retry_for_unknown_api(self):
        result = make_research(api_surface=APIType.UNKNOWN)
        self.assertTrue(should_retry(result))

    def test_retry_for_missing_evidence(self):
        result = make_research(evidence=[])
        self.assertTrue(should_retry(result))


if __name__ == "__main__":
    unittest.main()
