import base64
from contextlib import redirect_stdout
import gzip
import io
import json
from pathlib import Path
import tempfile
import unittest

from server_case_worker import attach_reference_evidence, attach_validation_diagnostics
from rerun_server_cases import print_review_report


class ReplayEvidenceTests(unittest.TestCase):
    def test_readable_packet_preserves_screening_flags_without_changing_private_file(self):
        report = {"turns": [{"case": "example", "turn": 1, "question": "An observation",
                             "recorded_answer": "Old answer", "screening_flags": ["guard:example"],
                             "revised_response": {"answer": "New reply", "known_failure_flags": ["example"]}}]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "revised-results.json"
            path.write_text(json.dumps(report))
            capture = io.StringIO()
            with redirect_stdout(capture):
                print_review_report(directory, report_format="json")
            lines = capture.getvalue().splitlines()
            self.assertEqual(lines[0], "BEGIN DAVE JSON REPORT")
            decoded = json.loads("\n".join(lines[1:-1]))
            self.assertEqual(decoded["turns"][0]["screening_flags"], ["guard:example"])
            self.assertNotIn("recorded_answer", decoded["turns"][0])
            self.assertEqual(json.loads(path.read_text()), report)

    def test_failed_reply_diagnostic_matches_exact_session_and_is_never_an_answer(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "validation-one.json").write_text(json.dumps({
                "session_id": "first", "question": "same question", "raw_answer": "Rejected candidate",
                "reason": "citation mismatch", "reference_ids": ["V1"],
                "credential": "must not export", "system": "must not export",
            }))
            report = {"turns": [{"session_id": s, "question": "same question", "status": "request_error"}
                                for s in ("first", "other")]}
            attach_validation_diagnostics(report, directory)
        first, other = report["turns"]
        self.assertEqual(first["validation_diagnostic"]["raw_answer"], "Rejected candidate")
        self.assertNotIn("validation_diagnostic", other)
        self.assertNotIn("revised_response", first)
        self.assertNotIn("credential", first["validation_diagnostic"])
        self.assertNotIn("system", first["validation_diagnostic"])
    def test_reference_pool_keeps_exact_passage_and_session_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            for index, session in enumerate(("first", "second")):
                (output / f"evidence-{index}.json").write_text(json.dumps({
                    "session_id": session, "question": "Same question",
                    "references": [{"id": "V2", "source": "official-source", "passage": "Checked text."}],
                }))
            report = {"turns": [{"session_id": session, "question": "Same question"} for session in ("first", "second")]}
            attach_reference_evidence(report, output)
        self.assertEqual(len(report["reference_catalog"]), 1)
        for turn in report["turns"]:
            key = turn["supplied_reference_map"]["V2"]
            self.assertEqual(report["reference_catalog"][key]["passage"], "Checked text.")

    def test_termux_report_roundtrip_keeps_replies_and_original_private_file(self):
        report = {"turns": [{"case": "example", "recorded_answer": "Old private reply", "revised_response": {"answer": "New reply"}}]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "revised-results.json"
            path.write_text(json.dumps(report))
            capture = io.StringIO()
            with redirect_stdout(capture):
                print_review_report(directory)
            lines = capture.getvalue().splitlines()
            decoded = json.loads(gzip.decompress(base64.b64decode("".join(lines[1:-1]))))
            self.assertNotIn("recorded_answer", decoded["turns"][0])
            self.assertEqual(decoded["turns"][0]["revised_response"]["answer"], "New reply")
            self.assertEqual(json.loads(path.read_text()), report)

    def test_compact_packet_preserves_errors_and_full_evidence_is_opt_in(self):
        report = {"reference_catalog": {"hash": {"passage": "Exact reference"}},
                  "turns": [{"case": "example", "turn": 1, "status": "request_error",
                             "error": "invalid citation", "model_attempts": 2}]}
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "revised-results.json").write_text(json.dumps(report))
            def capture(full):
                output = io.StringIO()
                with redirect_stdout(output):
                    print_review_report(directory, full=full)
                return json.loads(gzip.decompress(base64.b64decode("".join(output.getvalue().splitlines()[1:-1]))))
            compact, full = capture(False), capture(True)
        self.assertEqual(compact["kind"], "answer_review_packet")
        self.assertEqual(compact["turns"][0]["model_attempts"], 2)
        self.assertNotIn("reference_catalog", compact)
        self.assertEqual(full["reference_catalog"], report["reference_catalog"])


if __name__ == "__main__":
    unittest.main()
