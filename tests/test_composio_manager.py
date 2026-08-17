import unittest

from composio_tools.composio_manager import ComposioManager


class TestComposioManager(unittest.TestCase):
    def test_disabled_without_key(self):
        manager = ComposioManager(api_key=None)
        self.assertFalse(manager.enabled)
        self.assertIsNone(manager.find_mcp_server("Acme"))

    def test_extract_records_helpers(self):
        manager = ComposioManager(api_key=None)
        records = manager._extract_records({"items": [{"name": "Acme", "url": "https://acme.com/mcp"}]})
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["name"], "Acme")


if __name__ == "__main__":
    unittest.main()
