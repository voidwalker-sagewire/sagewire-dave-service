import json
from pathlib import Path
import tempfile
import unittest
import field_case_replay
from recover_replay_report import recover, BROKEN_REVISION


class RecoveryTests(unittest.TestCase):
    def fixture(self, root):
        code, output = root / 'code', root / 'output'
        code.mkdir(); output.mkdir()
        (code / 'field_case_replay.py').write_text(Path(field_case_replay.__file__).read_text())
        case = {'id': 'case', 'review_criteria': ['Keep facts'], 'turns': [{'question': 'First?'}, {'question': 'Second?'}]}
        (code / 'suite.json').write_text(json.dumps({'cases': [case]}))
        (output / 'run-info.json').write_text(json.dumps({'source_revision': BROKEN_REVISION,
            'suite': {'selection': 'fixed-replies', 'turns': 2}}))
        for n, question in enumerate(('First?', 'Second?')):
            (output / f'evidence-{n}.json').write_text(json.dumps({
                'session_id': 'actual-session', 'question': question, 'policy_revision': 'field-evidence-14',
                'answer': f'Actual answer {n}', 'sources': ['https://example.org'], 'reply_path': 'model',
                'model_attempts': 1, 'known_failure_flags': []}))
        return output

    def test_recovery_preserves_saved_answers_and_creates_no_requests(self):
        with tempfile.TemporaryDirectory() as d:
            output = self.fixture(Path(d))
            before = {p.name: p.read_bytes() for p in output.iterdir()}
            report = recover(output)
            self.assertEqual([r['revised_response']['answer'] for r in report['turns']], ['Actual answer 0', 'Actual answer 1'])
            self.assertEqual(report['summary']['turns'], 2)
            self.assertTrue(report['summary']['replay_complete'])
            self.assertEqual(report['summary']['clinical_review'], 'not_performed')
            self.assertEqual(before, {p.name: p.read_bytes() for p in output.iterdir()})

    def test_missing_or_mismatched_evidence_is_rejected(self):
        for mode in ('missing', 'wrong-question', 'duplicate', 'wrong-revision'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as d:
                output = self.fixture(Path(d))
                p = output / 'evidence-1.json'
                data = json.loads(p.read_text())
                if mode == 'missing': p.unlink()
                elif mode == 'wrong-question':
                    data['question'] = 'Invented question'; p.write_text(json.dumps(data))
                elif mode == 'duplicate': (output / 'evidence-2.json').write_text(p.read_text())
                else:
                    data['policy_revision'] = 'wrong'; p.write_text(json.dumps(data))
                with self.assertRaises(ValueError): recover(output)
