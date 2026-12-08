import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock

from dave_conversation import extract_reply_input, reply_tool
from replay_model_adapter import MODEL, MAX_TOKENS, ReplayMessages, request_options, usage_summary


class ModelComparisonTests(unittest.TestCase):
    def request(self):
        return dict(model=MODEL, max_tokens=1100, system="Unchanged clinical instructions",
                    messages=[{"role": "user", "content": "Private case"}],
                    tools=[reply_tool(["V1"])], tool_choice={"type": "tool", "name": "submit_field_reply"})

    def provider(self, model=MODEL):
        provider = Mock()
        provider.count_tokens.return_value = NS(input_tokens=1000)
        provider.create.return_value = NS(model=model, stop_reason="tool_use", usage=NS(input_tokens=1000, output_tokens=100),
                                         content=[NS(type="thinking"), NS(type="tool_use", name="submit_field_reply",
                                         input={"parts": [{"text": "Clarify the report.", "source_ids": []}]})])
        return provider

    def test_transport_preserves_prompt_history_and_original_schema(self):
        before = self.request()
        unchanged = copy.deepcopy(before)
        after = request_options(before)
        self.assertEqual(before, unchanged)
        for key in ("model", "system", "messages"):
            self.assertEqual(after[key], before[key])
        self.assertEqual(after["max_tokens"], MAX_TOKENS)
        self.assertEqual(after["tool_choice"]["type"], "auto")
        self.assertTrue(after["tools"][0]["strict"])
        self.assertEqual(after["extra_body"], {"output_config": {"effort": "medium"}})
        self.assertNotIn("maxItems", after["tools"][0]["input_schema"]["properties"]["parts"])
        with self.assertRaises(RuntimeError):
            request_options(dict(before, model="silent-fallback"))

    def test_usage_and_identity_are_recorded_without_case_or_prompt(self):
        with tempfile.TemporaryDirectory() as directory:
            provider = self.provider()
            wrapped = ReplayMessages(provider, directory)
            response = wrapped.create(**self.request())
            self.assertIn("Clarify", extract_reply_input(response))
            summary = usage_summary(directory)
            self.assertEqual(summary["returned_models"], [MODEL])
            self.assertAlmostEqual(summary["estimated_usd"], .006)
            ledger = (Path(directory) / "model-usage.jsonl").read_text()
            self.assertNotIn("Private case", ledger)
            self.assertNotIn("clinical instructions", ledger)
            self.assertFalse(summary["stopped"])

    def test_wrong_returned_model_stops_all_future_calls(self):
        with tempfile.TemporaryDirectory() as directory:
            provider = self.provider("another-model")
            wrapped = ReplayMessages(provider, directory)
            for _ in range(2):
                with self.assertRaises(RuntimeError):
                    wrapped.create(**self.request())
            self.assertEqual(provider.create.call_count, 1)
            self.assertTrue(usage_summary(directory)["stopped"])

    def test_budget_reserves_full_output_before_calling_provider(self):
        with tempfile.TemporaryDirectory() as directory:
            provider = self.provider()
            wrapped = ReplayMessages(provider, directory)
            wrapped.spent = 14.99
            with self.assertRaises(RuntimeError):
                wrapped.create(**self.request())
            provider.create.assert_not_called()
            self.assertTrue(usage_summary(directory)["stopped"])

    def test_provider_failure_never_retries_or_leaks_exception_text(self):
        with tempfile.TemporaryDirectory() as directory:
            provider = self.provider()
            provider.create.side_effect = RuntimeError("Secret credential in provider error")
            wrapped = ReplayMessages(provider, directory)
            for _ in range(2):
                with self.assertRaises(RuntimeError):
                    wrapped.create(**self.request())
            self.assertEqual(provider.create.call_count, 1)
            self.assertNotIn("Secret", (Path(directory) / "model-usage.jsonl").read_text())
            self.assertGreater(usage_summary(directory)["estimated_usd"], .16)

    def test_count_failure_stops_before_paid_generation(self):
        with tempfile.TemporaryDirectory() as directory:
            provider = self.provider()
            provider.count_tokens.side_effect = RuntimeError("access denied")
            wrapped = ReplayMessages(provider, directory)
            with self.assertRaises(RuntimeError):
                wrapped.create(**self.request())
            provider.create.assert_not_called()

    def test_auto_tools_does_not_make_ordinary_text_acceptable(self):
        with self.assertRaises(ValueError):
            extract_reply_input(NS(stop_reason="end_turn", content=[NS(type="text", text="Unvalidated advice")]))
        with self.assertRaises(ValueError):
            extract_reply_input(NS(stop_reason="max_tokens", content=[]))


if __name__ == "__main__":
    unittest.main()
