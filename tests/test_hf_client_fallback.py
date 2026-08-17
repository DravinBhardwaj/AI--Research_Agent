import unittest

from pydantic import BaseModel

from llm.hf_client import HFClient


class DemoSchema(BaseModel):
    value: int


class FakeMessage:
    def __init__(self, content):
        self.content = content


class FakeStructuredModel:
    def with_structured_output(self, schema):
        raise NotImplementedError("unsupported")


class TestHFClientFallback(unittest.TestCase):
    def test_extract_first_json_object(self):
        text = "prefix {\"value\": 3} suffix"
        extracted = HFClient._extract_first_json_object(text)
        self.assertEqual(extracted, '{"value": 3}')

    def test_invoke_structured_fallback(self):
        client = HFClient.__new__(HFClient)
        client.model = FakeStructuredModel()
        client._structured_cache = {}

        def fake_invoke(prompt):
            return FakeMessage('Here is output: {"value": 7}')

        client.invoke = fake_invoke

        result = HFClient.invoke_structured(client, "hello", DemoSchema)
        self.assertEqual(result.value, 7)

    def test_picks_valid_candidate_from_multiple_json_objects(self):
        client = HFClient.__new__(HFClient)
        client.model = FakeStructuredModel()
        client._structured_cache = {}

        def fake_invoke(prompt):
            return FakeMessage('noise {"foo": 1} more {"value": 9} tail')

        client.invoke = fake_invoke

        result = HFClient.invoke_structured(client, "hello", DemoSchema)
        self.assertEqual(result.value, 9)


if __name__ == "__main__":
    unittest.main()
