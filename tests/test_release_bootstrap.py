import importlib.util
import io
from pathlib import Path
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('release_bootstrap',Path(__file__).with_name('launch_release_recheck.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class ReleaseBootstrapTests(unittest.TestCase):
    def test_wrong_host_stops_before_source_or_credentials_are_read(self):
        with patch.object(m.os,'geteuid',return_value=0),patch.object(m.socket,'gethostname',return_value='piper-tts'),patch.object(m,'selected_api') as api,patch.object(m,'download') as download:
            with self.assertRaisesRegex(ValueError,'active Dave host'):m.main()
            api.assert_not_called();download.assert_not_called()

    def test_changed_file_is_rejected(self):
        with patch.object(m.urllib.request,'urlopen',return_value=io.BytesIO(b'changed')):
            with self.assertRaisesRegex(ValueError,'checksum mismatch'):m.download('https://example.invalid','0'*64)

    def test_ambiguous_api_selection_does_not_choose_a_container(self):
        with patch.object(m,'docker',side_effect=['api other','[]']):
            with self.assertRaisesRegex(ValueError,'one labeled'):m.selected_api()

if __name__=='__main__':unittest.main()
