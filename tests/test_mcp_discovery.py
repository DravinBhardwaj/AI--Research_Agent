import unittest

from services.mcp_discovery import build_mcp_candidates, extract_mcp_urls, normalize_website


class TestMCPDiscovery(unittest.TestCase):
    def test_normalize_website(self):
        self.assertEqual(normalize_website("acme.com"), "https://acme.com")
        self.assertEqual(normalize_website("https://acme.com/"), "https://acme.com")

    def test_extract_mcp_urls(self):
        markdown = "See https://docs.acme.com/mcp and https://acme.com/api/mcp for details"
        urls = extract_mcp_urls(markdown)
        self.assertIn("https://docs.acme.com/mcp", urls)
        self.assertIn("https://acme.com/api/mcp", urls)

    def test_build_candidates(self):
        urls = build_mcp_candidates("acme.com")
        self.assertEqual(
            urls,
            [
                "https://acme.com/mcp",
                "https://acme.com/.well-known/mcp",
                "https://acme.com/api/mcp",
                "https://acme.com/docs/mcp",
            ],
        )


if __name__ == "__main__":
    unittest.main()
