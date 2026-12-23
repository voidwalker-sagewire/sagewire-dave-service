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
from unittest.mock import Mock,patch

spec=importlib.util.spec_from_file_location('summary_install',Path(__file__).with_name('apply_record_summaries.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class RecordSummaryInstallTests(unittest.TestCase):
    def test_changed_download_cannot_be_installed(self):
        with patch.object(m.urllib.request,'urlopen',return_value=io.BytesIO(b'changed')):
            with self.assertRaisesRegex(RuntimeError,'checksum mismatch'):m.download('https://example.invalid','0'*64)

    def test_wrong_host_is_not_modified(self):
        with patch.object(m.os,'geteuid',return_value=0),patch.object(m.socket,'gethostname',return_value='piper-tts'):
            with self.assertRaisesRegex(RuntimeError,'active Dave host'):m.require_host()

    def test_prepare_accepts_reruns_and_rejects_unknown_files_without_writes(self):
        api={'Id':'api','Mounts':[{'Destination':'/data','RW':True}]}
        digest=lambda b:hashlib.sha256(b).hexdigest()
        files={'/module.py':b'old=1','/controller.py':b'old=2'}
        payload={'module':b'new=1','controller':b'new=2'}
        specs=[('/module.py','module',digest(b'old=1'),digest(b'new=1')),('/controller.py','controller',digest(b'old=2'),digest(b'new=2'))]
        helper=types.SimpleNamespace(containers=lambda:[],for_domain=lambda items,domain:[api],read_file=lambda cid,path:files[path],digest=digest,write_file=Mock())
        with patch.object(m,'SPECS',specs),patch.object(m,'download',side_effect=lambda url,sha:payload[url]):
            _,targets=m.prepare(helper);self.assertEqual(len(targets),2)
            for t in targets:files[t['path']]=t['after']
            self.assertEqual(m.prepare(helper)[1],[])
            files['/controller.py']=b'newer live deployment'
            with self.assertRaisesRegex(RuntimeError,'Unrecognized live file'):m.prepare(helper)
            helper.write_file.assert_not_called()

    def test_live_endpoint_smoke_uses_synthetic_data_and_no_model_or_rag(self):
        def run(args):
            self.assertEqual(args[:6],['docker','exec','-w','/app','api','python'])
            # The archived smoke extracts route/classes; the clinical candidate adds
            # a policy constant used by the answer model's default. Supply it
            # in the test namespace without changing the pinned installer.
            code=args[-1].replace("ns={'Optional':Optional", "ns={'CONVERSATION_POLICY_REVISION':'clinical-compatibility-test','Optional':Optional")
            return subprocess.check_output([sys.executable,'-c',code])
        m.summary_check(types.SimpleNamespace(run=run),{'Id':'api'})

    def test_pinned_payload_hashes_match_immutable_source(self):
        for path,url,prior,expected in m.SPECS:
            name=path.rsplit('/',1)[-1]
            result=subprocess.run(['git','show',m.REVISION+':'+name],capture_output=True)
            if result.returncode:self.skipTest('Historical installer payload is not present in this checkout')
            self.assertEqual(hashlib.sha256(result.stdout).hexdigest(),expected)

    def exercise(self,failed_check=False,anonymous=401):
        target={'container':'api','path':'/module.py','before':b'old','after':b'new','mode':'644'}
        files={'/module.py':b'old'};restored=[]
        docs={'ready':True,'vet_knowledge_docs':155};openapi={'paths':{'/vet/ask':{}}}
        def restore(targets):
            restored.extend(targets)
            for t in targets:files[t['path']]=t['before']
        helper=types.SimpleNamespace(api_get=lambda api,path:openapi if path=='/openapi.json' else docs,
            get_public=lambda path:(200,openapi) if path=='/openapi.json' else (anonymous,{}),
            record_targets=lambda targets,folder:[],read_file=lambda cid,path:files[path],
            write_file=lambda cid,path,data,mode:files.__setitem__(path,data),run=Mock(),wait_api=Mock(),restore=restore)
        with tempfile.TemporaryDirectory() as tmp,patch.object(m,'ROOT',Path(tmp)),patch.object(m,'prepare',return_value=({'Id':'api'},[target])),patch.object(m,'summary_check',side_effect=RuntimeError('summary check failed') if failed_check else None),contextlib.redirect_stdout(io.StringIO()):
            if failed_check or anonymous!=401:
                with self.assertRaises(RuntimeError):m.apply(helper)
            else:m.apply(helper)
            receipt=json.loads(next(Path(tmp).glob('*/receipt.json')).read_text())
        return receipt,restored,files

    def test_failed_summary_verification_rolls_back(self):
        receipt,restored,files=self.exercise(True)
        self.assertEqual(receipt['status'],'rolled_back');self.assertTrue(restored)
        self.assertEqual(files['/module.py'],b'old')

    def test_anonymous_access_failure_also_rolls_back(self):
        receipt,restored,files=self.exercise(anonymous=200)
        self.assertEqual(receipt['status'],'rolled_back');self.assertTrue(restored)

    def test_success_preserves_baseline_and_requires_later_signed_in_check(self):
        receipt,restored,files=self.exercise()
        self.assertEqual(receipt['status'],'installed');self.assertFalse(restored)
        self.assertEqual(receipt['signed_in_record_check'],'pending')
        self.assertEqual(receipt['model_calls'],0);self.assertFalse(receipt['animal_data_changed'])
        self.assertFalse(receipt['clinical_baseline_changed'])
        self.assertEqual(receipt['record_sources'],'empty')
        self.assertEqual(receipt['anonymous_record_status'],401)

if __name__=='__main__':unittest.main()
