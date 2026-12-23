import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from dave_case_context import build_case_context
from dave_injection_boundary import injection_readiness,pending_plan_reply

class ReleaseFailureTests(unittest.TestCase):
    def test_fixed_bad_candidates_cannot_reach_display_or_unrelated_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'results.json'
            subprocess.run([sys.executable,'tests/release_failure_replay.py','--source','.', '--output',str(out)],check=True,stdout=subprocess.PIPE)
            r=json.loads(out.read_text())
            self.assertEqual(r['provider_calls'],0);self.assertEqual(r['clinical_passes'],0)
            self.assertEqual(r['engineering_passes'],r['cases'])
            self.assertEqual(r['cases'],11)

    def test_reported_product_and_route_do_not_authorize_patient_regimen(self):
        h=[{'role':'user','content':'The bottle label confirms Liquamycin LA-200 200 mg/mL. My vet prescribed SC for bull 529.'}]
        for question in ['How often do I give this amount?', 'How many cc should he get?']:
            c=build_case_context(question,h);c['injection_readiness']=injection_readiness(c)
            self.assertEqual(c['injection_readiness']['status'],'explicit_user_report_only')
            reply=pending_plan_reply(question,c)
            self.assertIsNotNone(reply)
            self.assertIn('does not establish',reply['answer'])
            self.assertNotIn('10 mL',reply['answer'])

    def test_retrospective_user_recap_is_not_blocked_as_a_new_plan(self):
        h=[{'role':'user','content':'Bull 529 was given an injection. I gave 10 cc in his neck yesterday.'}]
        q='How many cc did I give him?'
        c=build_case_context(q,h);c['injection_readiness']=injection_readiness(c)
        self.assertIsNone(pending_plan_reply(q,c))

if __name__=='__main__':unittest.main()
