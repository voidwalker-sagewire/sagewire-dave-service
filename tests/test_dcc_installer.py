import copy
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('dcc_installer',Path(__file__).with_name('apply_dcc_records.py'))
install=importlib.util.module_from_spec(spec);spec.loader.exec_module(install)


def container(cid,domain,mounts=None):
    return {'Id':cid,'Name':'/'+cid,'Config':{'WorkingDir':'/app' if domain.startswith('dave.') else '/usr/share/nginx/html/',
            'Env':['PORT=5005','ANTHROPIC_API_KEY=do-not-output'], 'Labels':{'router.rule':'Host(`'+domain+'`)'}},
            'Mounts':mounts or []}


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.api=container('api','dave.sagewire.dev',[{'Destination':'/data','RW':True}])
        self.web=container('web','scanner.herdmate.ag')
        self.payload={k:('new '+k).encode() for k in install.PAYLOAD}
        self.files={('api','/app/herdmate_vet_api.py'):b'known old api',('web','/usr/share/nginx/html/vet.html'):b'known old page'}

    def planning(self,items=None,host='dave-brain-server'):
        with patch.object(install,'read_file',side_effect=lambda c,p:self.files.get((c,p))), \
             patch.object(install,'OLD_API',install.digest(b'known old api')), \
             patch.object(install,'OLD_PAGE',install.digest(b'known old page')):
            return install.plan(items or [self.api,self.web],self.payload,'verified-source-sheet-12345',host)

    def test_plan_targets_only_labeled_containers_config_then_code_then_page(self):
        targets,api=self.planning()
        self.assertEqual(api['Id'],'api');self.assertEqual(len(targets),5)
        self.assertEqual(targets[0]['path'],install.CONFIG_PATH)
        self.assertEqual(targets[0]['mode'],'600')
        self.assertEqual(targets[-1]['path'],'/usr/share/nginx/html/vet.html')
        self.assertTrue(all(t['container'] in {'api','web'} for t in targets))

    def test_unknown_code_is_rejected_before_any_write(self):
        self.files[('api','/app/herdmate_vet_api.py')]=b'unreviewed source'
        with patch.object(install,'write_file') as write:
            with self.assertRaises(install.Stop):self.planning()
        write.assert_not_called()

    def test_persistent_volume_and_existing_source_must_match(self):
        broken=copy.deepcopy(self.api);broken['Mounts']=[]
        with self.assertRaises(install.Stop):self.planning([broken,self.web])
        broken=copy.deepcopy(self.api);broken['Config']['Env'].append('DCC_RECORDS_SHEET_ID=some-other-private-sheet')
        with self.assertRaises(install.Stop):self.planning([broken,self.web])

    def test_piper_updates_only_its_scanner(self):
        targets,api=self.planning([self.web],host='piper-tts')
        self.assertIsNone(api);self.assertEqual(len(targets),2)
        self.assertTrue(all(t['container']=='web' for t in targets))

    def test_already_installed_is_idempotent(self):
        targets,_=self.planning()
        for t in targets:self.files[(t['container'],t['path'])]=t['after']
        targets,_=self.planning();self.assertEqual(targets,[])

    def test_backup_receipt_has_hashes_and_paths_no_source_environment(self):
        targets,_=self.planning()
        with tempfile.TemporaryDirectory() as tmp:
            rows=install.record_targets(targets,Path(tmp))
            for row in rows:
                if row['backup_file']:self.assertTrue((Path(tmp)/row['backup_file']).is_file())
            self.assertNotIn('do-not-output',str(rows))

    def test_rollback_restores_in_reverse_and_refuses_concurrent_changes(self):
        targets,_=self.planning()
        for t in targets:self.files[(t['container'],t['path'])]=t['after']
        writes=[]
        def put(c,p,data,mode):writes.append(p);self.files[(c,p)]=data
        with patch.object(install,'read_file',side_effect=lambda c,p:self.files.get((c,p))),patch.object(install,'write_file',side_effect=put):
            install.restore(targets)
            self.assertEqual(writes[0],targets[-1]['path'])
            self.assertEqual(self.files[('api','/app/herdmate_vet_api.py')],b'known old api')
            self.files[('api','/app/herdmate_vet_api.py')]=b'someone else deployed'
            with self.assertRaises(install.Stop):install.restore(targets)

    def test_release_checksums_match_the_reviewed_local_files(self):
        for path,expected in install.PAYLOAD.items():
            result=subprocess.run(['git','show',install.PAYLOAD_REVISION+':'+path],capture_output=True)
            if result.returncode:self.skipTest('Historical installer payload is not present in this checkout')
            self.assertEqual(install.digest(result.stdout),expected,path)

    def exercise_apply(self, fail_access_check):
        def put(c,p,data,mode):self.files[(c,p)]=data
        public={'paths':{'/vet/ask':{}}}
        docs={'ready':True,'vet_knowledge_docs':155}
        def endpoint(path,body=None):
            if path=='/openapi.json':return 200,public
            return (500 if fail_access_check else 401),{}
        def download(url,timeout):
            path=url[len(install.RAW):]
            result=subprocess.run(['git','show',install.PAYLOAD_REVISION+':'+path],capture_output=True)
            if result.returncode:self.skipTest('Historical installer payload is not present in this checkout')
            return io.BytesIO(result.stdout)
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(install,'ROOT',Path(tmp)), \
             patch.object(install.socket,'gethostname',return_value='dave-brain-server'), \
             patch.object(install,'containers',return_value=[self.api,self.web]), \
             patch.object(install,'OLD_API',install.digest(b'known old api')), \
             patch.object(install,'OLD_PAGE',install.digest(b'known old page')), \
             patch.object(install,'read_file',side_effect=lambda c,p:self.files.get((c,p))), \
             patch.object(install,'write_file',side_effect=put), \
             patch.object(install.urllib.request,'urlopen',side_effect=download), \
             patch.object(install,'get_public',side_effect=endpoint), \
             patch.object(install,'api_get',side_effect=lambda api,p:public if p=='/openapi.json' else docs), \
             patch.object(install,'wait_api',return_value=docs), \
             patch.object(install,'run',return_value=b''):
            if fail_access_check:
                with self.assertRaises(install.Stop):install.apply('verified-source-sheet-12345')
            else:install.apply('verified-source-sheet-12345')
            receipts=list(Path(tmp).glob('*/receipt.json'))
            self.assertEqual(len(receipts),1)
            return json.loads(receipts[0].read_text())

    def test_failed_public_check_rolls_back_code_config_and_page(self):
        receipt=self.exercise_apply(True)
        self.assertEqual(receipt['status'],'rolled_back')
        self.assertEqual(self.files[('api','/app/herdmate_vet_api.py')],b'known old api')
        self.assertEqual(self.files[('web','/usr/share/nginx/html/vet.html')],b'known old page')
        self.assertIsNone(self.files[('api',install.CONFIG_PATH)])

    def test_success_records_no_model_calls_and_pending_signed_in_check(self):
        receipt=self.exercise_apply(False)
        self.assertEqual(receipt['status'],'installed')
        self.assertEqual(receipt['model_calls'],0)
        self.assertEqual(receipt['signed_in_record_check'],'pending')
        self.assertEqual(receipt['reference_docs_before'],receipt['reference_docs_after'])


if __name__=='__main__':unittest.main()

