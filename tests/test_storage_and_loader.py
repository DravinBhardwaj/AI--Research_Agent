import tempfile
import unittest
from pathlib import Path

from services.csv_loader import CSVLoader
from services.json_storage import JSONStorage


class TestStorageAndLoader(unittest.TestCase):
    def test_json_storage_append_and_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "results.json"
            storage = JSONStorage(str(target))

            storage.append({"a": 1})
            storage.append({"a": 2})

            self.assertEqual(storage.load(), [{"a": 1}, {"a": 2}])

    def test_csv_loader_reads_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "companies.csv"
            target.write_text("id,app,website_hint\n1,Acme,acme.com\n", encoding="utf-8")

            rows = CSVLoader(str(target)).load()

            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["app"], "Acme")
            self.assertEqual(rows[0]["website_hint"], "acme.com")


if __name__ == "__main__":
    unittest.main()
