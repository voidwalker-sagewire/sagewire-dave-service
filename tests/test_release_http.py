"""HTTP interoperability for combined clinical + private-records candidate.
All source reads and provider calls are stubbed; no patient or cloud writes.
"""
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
import dave_dcc_records as dcc
from test_ask_endpoint import api
from test_dcc_records import fixture

class ReleaseHttpTests(unittest.TestCase):
    def test_records_require_authentication_at_actual_http_boundary(self):
        with TestClient(api.app) as c,patch.object(api.claude.messages,'create') as model:
            response=c.get('/vet/records/status')
            self.assertEqual(response.status_code,401)
            model.assert_not_called()

    def test_short_lookup_keeps_private_history_out_of_rag_and_legacy_memory(self):
        with TestClient(api.app) as c,patch.object(dcc,'read_snapshot',return_value=fixture()),patch.object(api,'search_knowledge') as search,patch.object(api,'search_memory') as memory,patch.object(api,'save_to_memory') as save,patch.object(api.claude.messages,'create') as model:
            r=c.post('/vet/ask',json={'question':'0353','records_mode':'dcc21'},headers={'Authorization':'Bearer synthetic'})
            self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(r.headers['cache-control'],'no-store')
            body=r.json();self.assertTrue(body['answer'].startswith('DCC 2.1 — UHF 0353 • ear tag 149'))
            self.assertEqual(body['records_status']['animal']['LIN'],'lin-calf')
            self.assertEqual(body['model_attempts'],0);self.assertEqual(body['sources'],[])
            self.assertNotIn('Needs review',body['answer'])
            for mock in [model,search,memory,save]:mock.assert_not_called()

    def test_critical_report_precedes_ambiguous_record_chooser(self):
        with TestClient(api.app) as c,patch.object(dcc,'read_snapshot',return_value=fixture()),patch.object(api,'search_knowledge') as search,patch.object(api,'search_memory') as memory,patch.object(api,'save_to_memory') as save,patch.object(api.claude.messages,'create') as model:
            r=c.post('/vet/ask',json={'question':'Ear tag 149: he cannot rise. Where should I inject?','records_mode':'dcc21'},headers={'Authorization':'Bearer synthetic'})
            self.assertEqual(r.status_code,200,r.text)
            body=r.json();self.assertIn('veterinarian now',body['answer'])
            self.assertEqual(body['records_status']['status'],'not_selected')
            self.assertEqual(body['model_attempts'],0)
            for mock in [model,search,memory,save]:mock.assert_not_called()

if __name__=='__main__':unittest.main()
