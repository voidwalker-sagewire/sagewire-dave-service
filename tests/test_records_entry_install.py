import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import Mock,patch

spec=importlib.util.spec_from_file_location('entry_install',Path(__file__).with_name('apply_records_entry.py'))
entry=importlib.util.module_from_spec(spec);spec.loader.exec_module(entry)


class EntryInstallTests(unittest.TestCase):
    def test_download_rejects_unverified_release(self):
        with patch.object(entry.urllib.request,'urlopen',return_value=io.BytesIO(b'changed content')):
            with self.assertRaises(RuntimeError):entry.download('https://example.invalid/release','0'*64)

    def test_unknown_live_file_is_rejected_without_writes(self):
        h=types.SimpleNamespace(for_domain=lambda items,domain:[{'Id':domain,'Mounts':[{'Destination':'/data','RW':True}]}],
            read_file=Mock(return_value=b'unrelated live edit'),digest=lambda b:__import__('hashlib').sha256(b).hexdigest() if b else None,
            write_file=Mock())
        with self.assertRaises(RuntimeError):entry.prepare(h,[])
        h.write_file.assert_not_called()

    def exercise(self,cache):
        html=b'<html>records test fixture</html>'
        targets=[{'container':'api','path':'/app/herdmate_vet_api.py','before':b'old','after':b'new','mode':'644'}]
        docs={'ready':True,'vet_knowledge_docs':155};openapi={'paths':{'/vet/ask':{}}};restored=[]
        def public(path,body=None):
            if path=='/openapi.json':return 200,openapi
            if path=='/vet/records/health':return 200,{'build':'records-3','history_question_guard':True}
            if path=='/vet/records/status':return 401,{}
            return 200,{'records_status':{'status':'connection_required'},'sources':[],'similar_past_cases':[]}
        h=types.SimpleNamespace(containers=lambda:[],api_get=lambda api,path:openapi if path=='/openapi.json' else docs,
            get_public=public,record_targets=lambda targets,folder:[],write_file=Mock(),run=Mock(),wait_api=Mock(),
            restore=lambda ts:restored.extend(ts))
        response=io.BytesIO(html);response.headers={'Cache-Control':cache}
        with tempfile.TemporaryDirectory() as tmp,patch.object(entry,'Path',side_effect=lambda p:Path(tmp) if p=='/var/lib/sagewire/records-entry' else Path(p)), \
             patch.object(entry,'prepare',return_value=(targets,{'Id':'api'},{'Id':'web'})), \
             patch.object(entry.urllib.request,'urlopen',return_value=response), \
             patch.object(entry,'SPECS',[('web','/entry','https://example.invalid/entry',{None},__import__('hashlib').sha256(html).hexdigest())]),contextlib.redirect_stdout(io.StringIO()):
            if 'no-store' in cache:entry.apply(h)
            else:
                with self.assertRaises(RuntimeError):entry.apply(h)
            receipt=json.loads(next(Path(tmp).glob('*/receipt.json')).read_text())
        return receipt,restored,h

    def test_missing_cache_header_rolls_back_instead_of_claiming_completion(self):
        receipt,restored,h=self.exercise('')
        self.assertEqual(receipt['status'],'rolled_back');self.assertTrue(restored)

    def test_success_requires_entry_cache_guard_and_anonymous_denial(self):
        receipt,restored,h=self.exercise('no-store, max-age=0')
        self.assertEqual(receipt['status'],'installed');self.assertFalse(restored)
        self.assertEqual(receipt['anonymous_record_status'],401);self.assertEqual(receipt['model_calls'],0)
        self.assertEqual(receipt['signed_in_record_check'],'pending')


if __name__=='__main__':unittest.main()
