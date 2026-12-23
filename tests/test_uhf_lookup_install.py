import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

spec=importlib.util.spec_from_file_location('uhf_install',Path(__file__).with_name('apply_uhf_lookup.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class LookupInstallTests(unittest.TestCase):
    def test_download_rejects_a_changed_payload(self):
        with patch.object(m.urllib.request,'urlopen',return_value=io.BytesIO(b'changed')):
            with self.assertRaisesRegex(RuntimeError,'checksum mismatch'):m.download('https://example.invalid','0'*64)

    def test_prepare_checks_all_files_and_is_idempotent(self):
        api={'Id':'api','Mounts':[{'Destination':'/data','RW':True}]};web={'Id':'web'}
        sha=lambda b:hashlib.sha256(b).hexdigest()
        files={('api','/app/herdmate_vet_api.py'):b'controller',('api','/module.py'):b'old=1',('web','/page.html'):b'old html'}
        payload={'module':b'new=1','page':b'new html'}
        specs=[('api','/module.py','module',sha(b'old=1'),sha(b'new=1')),('web','/page.html','page',sha(b'old html'),sha(b'new html'))]
        helper=types.SimpleNamespace(containers=lambda:[],for_domain=lambda items,domain:[api if domain.startswith('dave.') else web],read_file=lambda cid,path:files[(cid,path)],digest=sha,write_file=Mock())
        with patch.object(m,'API_SHA',sha(b'controller')),patch.object(m,'specs',return_value=specs),patch.object(m,'download',side_effect=lambda url,expected:payload[url]):
            _,_,targets=m.prepare(helper);self.assertEqual(len(targets),2)
            for t in targets:files[(t['container'],t['path'])]=t['after']
            self.assertEqual(m.prepare(helper)[2],[])
            files[('web','/page.html')]=b'unrecognized edit'
            with self.assertRaisesRegex(RuntimeError,'Unrecognized live file'):m.prepare(helper)
            helper.write_file.assert_not_called()

    def test_live_smokes_use_only_synthetic_patients_without_network(self):
        def run(args):
            self.assertEqual(args[:4],['docker','exec','api','python'])
            return subprocess.check_output([sys.executable,'-c',args[-1]])
        helper=types.SimpleNamespace(run=run)
        m.lookup_check(helper,{'Id':'api'});m.renderer_check(helper,{'Id':'api'})

    def exercise_apply(self,fail=False):
        target={'container':'api','path':'/module.py','before':b'old','after':b'new','mode':'644'}
        files={('api','/module.py'):b'old'};restored=[]
        docs={'ready':True,'vet_knowledge_docs':155};openapi={'paths':{'/vet/ask':{}}}
        def restore(targets):
            restored.extend(targets)
            for t in targets:files[(t['container'],t['path'])]=t['before']
        helper=types.SimpleNamespace(api_get=lambda api,path:openapi if path=='/openapi.json' else docs,
            get_public=lambda path:(200,openapi) if path=='/openapi.json' else (401,{}),
            record_targets=lambda targets,folder:[],read_file=lambda cid,path:files[(cid,path)],
            write_file=lambda cid,path,data,mode:files.__setitem__((cid,path),data),run=Mock(),wait_api=Mock(),restore=restore)
        with tempfile.TemporaryDirectory() as tmp,patch.object(m,'Path',side_effect=lambda p:Path(tmp) if p=='/var/lib/sagewire/uhf-lookup' else Path(p)),patch.object(m,'prepare',return_value=({'Id':'api'},{'Id':'web'},[target])),patch.object(m,'renderer_check'),patch.object(m,'lookup_check'),patch.object(m,'asset_check',side_effect=RuntimeError('asset mismatch') if fail else None),contextlib.redirect_stdout(io.StringIO()):
            if fail:
                with self.assertRaisesRegex(RuntimeError,'asset mismatch'):m.apply(helper)
            else:m.apply(helper)
            receipt=json.loads(next(Path(tmp).glob('*/receipt.json')).read_text())
        return receipt,restored,files

    def test_asset_failure_rolls_back_instead_of_claiming_install(self):
        receipt,restored,files=self.exercise_apply(True)
        self.assertEqual(receipt['status'],'rolled_back');self.assertTrue(restored)
        self.assertEqual(files[('api','/module.py')],b'old')

    def test_receipt_keeps_live_signed_in_check_pending_and_zero_model_calls(self):
        receipt,restored,files=self.exercise_apply()
        self.assertEqual(receipt['status'],'installed');self.assertFalse(restored)
        self.assertEqual(receipt['signed_in_record_check'],'pending')
        self.assertEqual(receipt['model_calls'],0);self.assertFalse(receipt['animal_data_changed'])
        self.assertFalse(receipt['clinical_baseline_changed'])
        self.assertEqual(receipt['anonymous_record_status'],401)

if __name__=='__main__':unittest.main()
