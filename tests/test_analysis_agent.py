import tempfile
import unittest
from pathlib import Path

from agents.analysis_agent import AnalysisAgent
from services.json_storage import JSONStorage


class TestAnalysisAgent(unittest.TestCase):
    def test_generate_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "results.json"
            storage = JSONStorage(str(target))
            storage.save(
                [
                    {
                        "app_name": "A",
                        "website": "https://a.example",
                        "category": "CRM",
                        "one_line_description": "A",
                        "auth_method": "OAuth2",
                        "self_serve": True,
                        "self_serve_reason": "Open signup",
                        "api_surface": "REST",
                        "api_summary": "REST",
                        "mcp_available": False,
                        "mcp_url": None,
                        "buildability": "Yes",
                        "blocker": None,
                        "evidence": [{"title": "Docs", "url": "https://a.example/docs", "notes": "x"}],
                        "confidence": 0.9,
                        "processing_time": 0.0,
                    },
                    {
                        "app_name": "B",
                        "website": "https://b.example",
                        "category": "Support",
                        "one_line_description": "B",
                        "auth_method": "API Key",
                        "self_serve": False,
                        "self_serve_reason": "Sales required",
                        "api_surface": "GraphQL",
                        "api_summary": "GraphQL",
                        "mcp_available": False,
                        "mcp_url": None,
                        "buildability": "Partial",
                        "blocker": "No sandbox",
                        "evidence": [{"title": "Docs", "url": "https://b.example/docs", "notes": "y"}],
                        "confidence": 0.7,
                        "processing_time": 0.0,
                    },
                ]
            )

            agent = AnalysisAgent()
            agent.storage = storage

            report = agent.generate_report()

            self.assertEqual(report["authentication"], {"OAuth2": 1, "API Key": 1})
            self.assertEqual(report["api_surface"], {"REST": 1, "GraphQL": 1})
            self.assertEqual(report["self_serve"], {"Self Serve": 1, "Gated": 1})
            self.assertEqual(report["buildability"], {"Yes": 1, "Partial": 1})
            self.assertEqual(report["common_blockers"], {"No sandbox": 1})
            self.assertEqual(report["average_confidence"], 0.8)

    def test_average_confidence_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "results.json"
            storage = JSONStorage(str(target))
            storage.save([])

            agent = AnalysisAgent()
            agent.storage = storage

            self.assertEqual(agent.average_confidence(), 0.0)


if __name__ == "__main__":
    unittest.main()
