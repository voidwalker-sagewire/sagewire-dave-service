import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock

from dave_conversation import extract_reply_input, reply_tool, parse_grounded_answer
from replay_model_adapter import MODEL, MAX_TOKENS, ReplayMessages, request_options, usage_summary, normalize_response


class ModelComparisonTests(unittest.TestCase):
    def request(self):
        return dict(model=MODEL, max_tokens=1100, system="Unchanged clinical instructions",
                    messages=[{"role": "user", "content": "Private case"}],
                    tools=[reply_tool(["V1"])], tool_choice={"type": "tool", "name": "submit_field_reply"})

    def provider(self, model=MODEL):
        provider = Mock()
        provider.count_tokens.return_value = NS(input_tokens=1000)
        provider.create.return_value = NS(model=model, stop_reason="end_turn", usage=NS(input_tokens=1000, output_tokens=100),
                                         content=[NS(type="thinking"), NS(type="text", text=json.dumps(
                                         {"parts": [{"text": "Clarify the report.", "source_ids": []}]}))])
        return provider

    def test_transport_preserves_prompt_history_and_original_schema(self):
        before = self.request()
        unchanged = copy.deepcopy(before)
        after = request_options(before)
        self.assertEqual(before, unchanged)
        for key in ("model", "messages"):
            self.assertEqual(after[key], before[key])
        self.assertEqual(after["max_tokens"], MAX_TOKENS)
        self.assertTrue(after["system"].startswith(before["system"]))
        self.assertNotIn("tools", after)
        self.assertNotIn("tool_choice", after)
        config = after["extra_body"]["output_config"]
        self.assertEqual(config["effort"], "medium")
        self.assertEqual(config["format"]["type"], "json_schema")
        self.assertNotIn("maxItems", config["format"]["schema"]["properties"]["parts"])
        self.assertEqual(config["format"]["schema"]["properties"]["parts"]["items"]["properties"]["source_ids"]["items"]["enum"], ["V1"])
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

    def test_structured_transport_rejects_prose_fences_duplicates_and_legacy(self):
        for text in ("Give a shot", '```json\n{"parts": []}\n```',
                     '{"answer":"Legacy", "source_ids":[]}',
                     '{"parts": [], "parts": []}', '{"parts": []}',
                     '{"parts":[{"text":"Claim [1]", "source_ids":[]}]}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                normalize_response(NS(model=MODEL, usage=NS(), stop_reason="end_turn",
                                      content=[NS(type="text", text=text)]))

    def test_unknown_source_is_still_rejected_by_original_citation_validator(self):
        raw = json.dumps({"parts": [{"text": "A claim.", "source_ids": ["V999"]}]})
        response = normalize_response(NS(model=MODEL, usage=NS(), stop_reason="end_turn",
                                          content=[NS(type="text", text=raw)]))
        with self.assertRaises(ValueError):
            parse_grounded_answer(extract_reply_input(response), {})

    def test_structured_transport_rejects_tools_multiple_blocks_and_truncation(self):
        for reason, content in (("max_tokens", []), ("refusal", []),
                                ("tool_use", [NS(type="tool_use")]),
                                ("end_turn", [NS(type="text"), NS(type="text")])):
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                normalize_response(NS(model=MODEL, usage=NS(), stop_reason=reason, content=content))

    def test_invalid_structured_output_is_rejected_and_only_one_repair_is_allowed_by_service(self):
        with tempfile.TemporaryDirectory() as directory:
            provider = self.provider()
            provider.create.return_value.content = [NS(type="text", text="Unstructured prose")]
            wrapped = ReplayMessages(provider, directory)
            response = wrapped.create(**self.request())
            with self.assertRaises(ValueError):
                extract_reply_input(response)
            self.assertFalse(wrapped.stopped)
            rows = [json.loads(x) for x in (Path(directory) / "model-usage.jsonl").read_text().splitlines()]
            self.assertIn("transport_error", rows[0])
            self.assertNotIn("Unstructured prose", json.dumps(rows))

    def test_auto_tools_does_not_make_ordinary_text_acceptable(self):
        with self.assertRaises(ValueError):
            extract_reply_input(NS(stop_reason="end_turn", content=[NS(type="text", text="Unvalidated advice")]))
        with self.assertRaises(ValueError):
            extract_reply_input(NS(stop_reason="max_tokens", content=[]))


if __name__ == "__main__":
    unittest.main()
