import hashlib
import json
import unittest
from unittest.mock import patch
import release_case_launcher as m

class ReleaseLauncherTests(unittest.TestCase):
    def test_unknown_live_source_stops_before_provider_or_container_launch(self):
        row={'State':{'Running':True},'Config':{'Labels':{'host':'dave.sagewire.dev'},'Image':'dave:known'}}
        with patch.object(m.base,'docker',side_effect=[json.dumps([row]),'unknown source']) as docker:
            with self.assertRaisesRegex(ValueError,'Unrecognized live API'):m.inspect_live('api')
            self.assertEqual(docker.call_count,2)
            self.assertEqual(docker.call_args.args[0][:3],['exec','api','cat'])

    def test_non_api_container_cannot_supply_credentials(self):
        row={'State':{'Running':True},'Config':{'Labels':{},'Image':'other'}}
        with patch.object(m.base,'docker',return_value=json.dumps([row])) as docker:
            with self.assertRaisesRegex(ValueError,'not the public Dave API'):m.inspect_live('other')
            self.assertEqual(docker.call_count,1)

    def test_model_and_profile_match_frozen_comparison_configuration(self):
        import replay_model_adapter as adapter
        self.assertEqual(m.MODEL,adapter.MODEL);self.assertEqual(m.PROFILE,adapter.PROFILE)
        self.assertEqual(adapter.BUDGET_USD,15.0)

if __name__=='__main__':unittest.main()
