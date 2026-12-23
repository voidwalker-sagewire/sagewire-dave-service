import unittest
import json
from pathlib import Path
import tempfile
import rerun_server_cases as rerun


class RerunConfigurationTests(unittest.TestCase):
    def configuration(self):
        return {"Name": "/dave-case-replay-example", "State": {"Running": False},
                "Config": {"Env": ["CHROMA_HOST=127.0.0.1", "CHROMA_DB_PATH=/replay-data", "ANTHROPIC_API_KEY=test-placeholder"]},
                "Mounts": [{"Destination": destination, "Source": "/var/tmp/dave-case-replay-example/" + name}
                           for destination, name in (("/replay-code", "code"), ("/replay-data", "data"), ("/replay-output", "output"))]}

    def test_stopped_isolated_configuration_enables_private_diagnostics(self):
        config = self.configuration()
        mounts, environment = rerun.replay_configuration(config)
        self.assertEqual(environment["DAVE_REPLAY_DIAGNOSTICS_DIR"], "/replay-output")
        self.assertEqual(environment["CHROMA_HOST"], "127.0.0.1")
        self.assertEqual(mounts["/replay-data"], "/var/tmp/dave-case-replay-example/data")

    def test_production_running_or_external_db_configuration_is_rejected(self):
        for change in ("production", "running", "external_db", "unexpected_mount"):
            config = self.configuration()
            if change == "production":
                config["Name"] = "/live-dave"
            elif change == "running":
                config["State"]["Running"] = True
            elif change == "external_db":
                config["Config"]["Env"][0] = "CHROMA_HOST=live-db"
            else:
                config["Mounts"][0]["Source"] = "/production/data"
            with self.subTest(change=change), self.assertRaises(ValueError):
                rerun.replay_configuration(config)

    def test_fresh_suite_selection_uses_pinned_fixture_without_altering_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = '{"cases": [{"turns": [{"question": "old"}]}]}'
            fresh = (Path(__file__).parent / "fact_retention_cases.json").read_bytes()
            (root / "suite.json").write_text(original)
            (root / "fact-retention-cases.json").write_bytes(fresh)
            previous = rerun.select_replay_suite(root, "previous")
            self.assertEqual((root / "suite.json").read_text(), original)
            selected = rerun.select_replay_suite(root, "fact-retention")
            self.assertEqual(selected["turns"], 48)
            self.assertNotEqual(previous["sha256"], selected["sha256"])
            self.assertEqual((root / "suite.json").read_bytes(), fresh)
            self.assertEqual((root / "fact-retention-cases.json").read_bytes(), fresh)
            with self.assertRaises(ValueError):
                rerun.select_replay_suite(root, "arbitrary")

    def test_targeted_selection_keeps_original_turns_and_fails_on_missing_case(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cases = [{"id": name, "review_criteria": ["Preserve observations"], "turns": [{"question": name + " original wording"}]} for name in
                     ("thin_bull", "two_animals", "hoof_medication", "ankle_wound", "unrelated")]
            original = json.dumps({"cases": cases})
            (root / "suite.json").write_text(original)
            fresh = (Path(__file__).parent / "fact_retention_cases.json").read_bytes()
            (root / "fact-retention-cases.json").write_bytes(fresh)
            selected = rerun.select_replay_suite(root, "fixed-replies")
            result = json.loads((root / "suite.json").read_bytes())
            self.assertEqual(selected["cases"], 8)
            self.assertEqual(selected["turns"], 12)
            self.assertEqual(result["cases"][:4], cases[:4])
            self.assertIsInstance(result['limitations'], list)
            # Exercise the selected suite through final report assembly, not
            # merely selection/counting: this catches late metadata failures.
            from unittest.mock import patch
            import field_case_replay as replay
            def response(url, payload=None):
                return ({"conversation_policy_revision": replay.POLICY_REVISION} if payload is None else
                        {"answer": "Recorded test response", "conversation_policy_revision": replay.POLICY_REVISION})
            with patch.object(replay, 'request_json', side_effect=response):
                report = replay.replay(result, 'http://127.0.0.1:5006')
            self.assertTrue(report['summary']['replay_complete'])
            self.assertEqual(report['summary']['turns'], 12)
            self.assertEqual(report['limitations'], result['limitations'])
            self.assertEqual((root / "fact-retention-cases.json").read_bytes(), fresh)
            (root / "suite.json").write_text('{"cases": []}')
            with self.assertRaises(ValueError):
                rerun.select_replay_suite(root, "fixed-replies")


if __name__ == "__main__":
    unittest.main()
