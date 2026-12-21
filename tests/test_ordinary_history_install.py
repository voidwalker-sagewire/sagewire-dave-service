import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import types
import unittest
from unittest.mock import Mock,patch

spec=importlib.util.spec_from_file_location('ordinary_install',Path(__file__).with_name('apply_ordinary_history.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class OrdinaryInstallerTests(unittest.TestCase):
    def test_checksum_failure_prevents_loading_a_changed_release(self):
        with patch.object(m.urllib.request,'urlopen',return_value=io.BytesIO(b'changed payload')):
            with self.assertRaisesRegex(RuntimeError,'checksum mismatch'):m.download('https://example.invalid','0'*64)
    def test_unknown_api_controller_stops_before_download_or_write(self):
        api={'Id':'api','Mounts':[{'Destination':'/data','RW':True}]}
        helper=types.SimpleNamespace(containers=lambda:[],for_domain=lambda items,domain:[api],read_file=lambda cid,path:b'unknown',digest=lambda b:'unknown')
        with patch.object(m,'download') as download:
            with self.assertRaisesRegex(RuntimeError,'Unrecognized API controller'):m.prepare(helper)
            download.assert_not_called()
    def test_renderer_check_executes_only_synthetic_history(self):
        def run(args):
            self.assertEqual(args[:4],['docker','exec','api','python'])
            return subprocess.check_output([sys.executable,'-c',args[-1]])
        m.renderer_check(types.SimpleNamespace(run=run),{'Id':'api'})

if __name__=='__main__':unittest.main()
