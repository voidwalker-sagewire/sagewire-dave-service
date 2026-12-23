import ast
import asyncio
import copy
import json
import os
from pathlib import Path
import types
import tempfile
import unittest
from unittest.mock import Mock, patch
from datetime import datetime

import dave_dcc_records as dcc


def fixture():
    return {"read_at":"2026-12-19T19:00:00+00:00", "user":{"subject":"verified-sub","email":"owner@example.com"}, "tables":{
        "animals":[{"LIN":"lin-cow", "FarmID":"DCC", "EarTag":"149", "AnimalType":"Cow", "Status":"Active", "UHFNumber":"740086010000149"},
                   {"LIN":"lin-calf", "FarmID":"DCC", "EarTag":"149", "AnimalType":"Heifer", "Status":"Active", "UHFNumber":"740086010000353", "BirthDate":"2026-03-27"},
                   {"LIN":"lin-other", "FarmID":"DCC", "EarTag":"83", "AnimalType":"Steer", "Status":"Active"}],
        "weights":[{"WeightID":"w1", "LIN":"lin-calf", "WeightLb":"540", "WeighedAt":"12/10/2026 0:00:00", "Void reason":""},
                   {"WeightID":"void", "LIN":"lin-calf", "WeightLb":"999", "Void reason":"mistake"},
                   {"WeightID":"other", "LIN":"lin-cow", "WeightLb":"1300", "Void reason":""}],
        "treatments":[{"TreatmentID":"t1", "Animal":"lin-calf", "GivenAt":"12/10/2026", "Product":"Recorded product", "Amount":"2", "Unit":"cc", "Route":"Other", "RecordStatus":"Recorded", "WithdrawalStatus":"Needs review", "Group work":"g1"},
                      {"TreatmentID":"v1", "Animal":"lin-calf", "RecordStatus":"Voided"},
                      {"TreatmentID":"x1", "Animal":"lin-cow", "Product":"Other animal's product", "RecordStatus":"Recorded"}],
        "cases":[{"CaseID":"c1", "Animal":"lin-calf", "OpenedAt":"12/10/2026", "Reason":"Historic reason", "Status":"Open"}]
    }}


class SelectionTests(unittest.TestCase):
    def test_reused_tag_asks_before_joining_histories(self):
        s=fixture()
        for animal in s['tables']['animals']:animal['UHFNumber']=''
        selected=dcc.choose(s,"What treatments did calf 149 get?")
        self.assertEqual(selected["status"],"clarification_required")
        self.assertEqual(len(selected["choices"]),2)

    def test_unique_uhf_takes_priority_over_old_selection_with_matching_ear_tag(self):
        selected=dcc.choose(fixture(),"What did calf 149 get?",selected_lin="lin-calf")
        self.assertEqual(selected["animal"]["LIN"],"lin-cow")

    def test_exact_epc_and_tail_alias(self):
        for tag in ("740086010000353","000353"):
            self.assertEqual(dcc.choose(fixture(),"What is her history?",tag)["animal"]["LIN"],"lin-calf")
        self.assertEqual(dcc.choose(fixture(),"history?","53")["status"],"not_found")

    def test_short_uhf_number_is_zero_padded_before_ear_tag(self):
        for query in ['149','0149','353','0353']:
            expected='lin-cow' if query.endswith('149') else 'lin-calf'
            self.assertEqual(dcc.choose(fixture(),'history?',query)['animal']['LIN'],expected)

    def test_unique_uhf_match_excludes_other_ear_tag_candidates(self):
        s=fixture();s['tables']['animals'][2]['EarTag']='0353'
        self.assertEqual(dcc.choose(s,'What weights are recorded for tag 0353?')['animal']['LIN'],'lin-calf')

    def test_new_identifier_replaces_a_removed_previous_selection(self):
        self.assertEqual(dcc.choose(fixture(),'tag 0353',selected_lin='removed')['animal']['LIN'],'lin-calf')
        self.assertEqual(dcc.choose(fixture(),'What did she get?',selected_lin='removed')['status'],'clarification_required')

    def test_suffix_collision_does_not_fall_back_to_unique_ear_tag(self):
        s=fixture();s['tables']['animals'][2].update(UHFNumber='123456780000353',EarTag='0353',Status='Sold')
        result=dcc.choose(s,'calf 0353')
        self.assertEqual(result['status'],'clarification_required')
        self.assertEqual({a['LIN'] for a in result['choices']},{'lin-calf','lin-other'})
        self.assertEqual(dcc.choose(s,'calf 0353',selected_lin='lin-other')['animal']['LIN'],'lin-other')

    def test_full_uhf_resolves_suffix_collision(self):
        s=fixture();s['tables']['animals'][2]['UHFNumber']='123456780000353'
        self.assertEqual(dcc.choose(s,'UHF 740086010000353')['animal']['LIN'],'lin-calf')

    def test_duplicate_full_uhf_never_selects_one_record_automatically(self):
        s=fixture();s['tables']['animals'][2]['UHFNumber']='740086010000353'
        result=dcc.choose(s,'UHF 740086010000353')
        self.assertEqual(result['status'],'clarification_required')
        self.assertEqual(len(result['choices']),2)

    def test_unknown_uhf_suffix_falls_back_to_exact_ear_tag(self):
        self.assertEqual(dcc.choose(fixture(),'steer 83')['animal']['LIN'],'lin-other')
        self.assertEqual(dcc.choose(fixture(),'tag 9999')['status'],'not_found')

    def test_explicit_ear_tag_uses_secondary_identifier_even_with_uhf_match(self):
        for label in ['ear tag','printed tag','handwritten tag']:
            result=dcc.choose(fixture(),label+' 149')
            self.assertEqual(result['status'],'clarification_required')
            self.assertEqual(len(result['choices']),2)

    def test_full_lin_lf_and_deictic_followup_stay_supported(self):
        s=fixture();s['tables']['animals'][1]['LF840Number']='840123456789012'
        for tag in ['lin-calf','840123456789012']:
            self.assertEqual(dcc.choose(s,'history?',tag)['animal']['LIN'],'lin-calf')
        self.assertEqual(dcc.choose(s,'What did she get?',selected_lin='lin-calf')['animal']['LIN'],'lin-calf')

    def test_bare_tag_and_units_are_not_confused(self):
        self.assertEqual(dcc.choose(fixture(),'353')['animal']['LIN'],'lin-calf')
        self.assertEqual(dcc.choose(fixture(),'He weighs 353 lb and got 2 cc')['status'],'not_selected')

    def test_no_suffix_cross_patient_history_or_source_changes(self):
        s=fixture();before=copy.deepcopy(s)
        for query,weight in [('0353','540'),('0149','1300')]:
            a=dcc.choose(s,'tag '+query)['animal'];h=dcc.history(s,a)
            self.assertEqual(h['weights'][0]['WeightLb'],weight)
            self.assertIn('UHF '+query,dcc.history_answer(h))
        self.assertEqual(s,before)

    def test_new_animal_overrides_previous_selection(self):
        self.assertEqual(dcc.choose(fixture(),"What about steer 83?",selected_lin="lin-calf")["animal"]["LIN"],"lin-other")

    def test_multiple_animals_not_blended(self):
        self.assertEqual(dcc.choose(fixture(),"Compare calf 149 and steer 83")["status"],"clarification_required")

    def test_no_identifier_does_not_claim_lookup(self):
        self.assertEqual(dcc.choose(fixture(),"He is eating")["status"],"not_selected")


class HistoryTests(unittest.TestCase):
    def test_animal_number_and_plain_record_requests_are_record_reads(self):
        for question in ['0353','353','0353?','#0353','calf 0353','UHF 0353',
                         'What about calf 0353?', 'Tell me about calf 0353',
                         'What did calf 0353 get?', 'What did calf 0353 receive?',
                         'Show treatments for calf 0353', 'List weights for calf 0353',
                         "What's recorded for calf 0353?"]:
            with self.subTest(question=question):self.assertTrue(dcc.is_history_question(question))
        for question in ['What did she get?', 'Show her history', 'Summarize the records']:
            with self.subTest(question=question):self.assertTrue(dcc.is_history_question(question,'lin-calf'))

    def test_clinical_decisions_and_images_do_not_become_plain_record_reads(self):
        for question in ['Calf 0353 is struggling to breathe',
                         'What treatment for calf 0353?', 'Can I give calf 0353 a shot?',
                         'What could calf 0353 get?', 'What treatments would calf 0353 receive?',
                         'What should calf 0353 get?', 'Is calf 0353 safe to sell?',
                         'What treatments did calf 0353 get? She is down now.',
                         'What weights are recorded for calf 0353? Temperature 101.1.',
                         '0353 101.1', 'Show treatments for calf 0353 and give 20 cc']:
            with self.subTest(question=question):self.assertFalse(dcc.is_history_question(question,'lin-calf'))
        self.assertFalse(dcc.is_history_question('0353',has_image=True))
        self.assertFalse(dcc.is_history_question('Show her treatments','lin-calf',has_image=True))
        self.assertFalse(dcc.is_history_question('Show her history'))

    def test_records_only_question_does_not_capture_mixed_clinical_urgency(self):
        self.assertTrue(dcc.is_history_question('What treatments and weights are recorded for calf 149?'))
        self.assertFalse(dcc.is_history_question('What weights are recorded for calf 149? He is struggling to breathe.'))
        self.assertFalse(dcc.is_history_question('What treatments could help calf 149 breathe?'))

    def test_history_render_keeps_treatment_facts_and_names_missing_withdrawal_input(self):
        s=fixture();h=dcc.history(s,s['tables']['animals'][1]);text=dcc.history_answer(h)
        self.assertIn('540 lb',text);self.assertIn('2 cc',text);self.assertIn('route: Other',text)
        self.assertNotIn('Needs review',text);self.assertNotIn("Other animal's product",text)
        self.assertNotIn('not verified current findings',text)
        self.assertIn('Withdrawal period not set: Recorded product.',text)

    def test_lin_join_no_other_animal_or_void_entry(self):
        s=fixture(); h=dcc.history(s,s["tables"]["animals"][1])
        self.assertEqual(h["counts"]["weights"],1)
        self.assertEqual(h["counts"]["treatments"],1)
        self.assertEqual(h["weights"][0]["WeightLb"],"540")
        self.assertEqual(h["treatments"][0]["Route"],"Other")
        self.assertEqual(h["treatments"][0]["WithdrawalStatus"],"Needs review")
        self.assertNotIn("Other animal's product",json.dumps(h))

    def test_group_duplicate_exact_key_included_once(self):
        s=fixture();s["tables"]["treatments"].append(copy.deepcopy(s["tables"]["treatments"][0]))
        self.assertEqual(dcc.history(s,s["tables"]["animals"][1])["counts"]["treatments"],1)

    def test_conflicting_duplicate_fails(self):
        s=fixture();t=copy.deepcopy(s["tables"]["treatments"][0]);t["Amount"]="8";s["tables"]["treatments"].append(t)
        with self.assertRaises(dcc.RecordsError):dcc.history(s,s["tables"]["animals"][1])

    def test_correction_replaces_prior_entry(self):
        s=fixture();s["tables"]["treatments"].append({"TreatmentID":"t2","Animal":"lin-calf","CorrectsTreatment":"t1","RecordStatus":"Recorded","Amount":"3"})
        h=dcc.history(s,s["tables"]["animals"][1]);self.assertEqual([t["TreatmentID"] for t in h["treatments"]],["t2"])

    def test_empty_history_is_scoped_not_never_treated(self):
        s=fixture();h=dcc.history(s,s["tables"]["animals"][2]);self.assertEqual(h["counts"]["weights"],0)
        self.assertIn("Legacy archives",h["coverage"])
        self.assertIn("NOT that no treatment",dcc.PATIENT_RULES)

    def test_date_order_and_omissions_disclosed(self):
        s=fixture();s["tables"]["weights"]=[{"WeightID":str(i),"LIN":"lin-calf","WeighedAt":"12/19/2026", "WeightLb":str(i)} for i in range(65)]
        h=dcc.history(s,s["tables"]["animals"][1]);self.assertEqual(h["omitted"]["weights"],5)
        self.assertGreater(dcc.date_key("12/10/2026"),dcc.date_key("2/10/2026"))


class WithdrawalPresentationTests(unittest.TestCase):
    def treatment(self, **changes):
        t=copy.deepcopy(fixture()['tables']['treatments'][0]);t.update(changes);return t

    def test_missing_optional_details_do_not_invalidate_saved_end_date(self):
        t=self.treatment(MeatHoldUntil='12/31/2026 0:00:00',LotNumber='',InstructionsSource='',Veterinarian='',WithdrawalBasis='',VetInstructions='')
        self.assertEqual(dcc.withdrawal_information(t)['missing'],[])
        s=fixture();s['tables']['treatments']=[t];answer=dcc.history_answer(dcc.history(s,s['tables']['animals'][1]))
        self.assertIn('meat withdrawal ends: 12/31/2026',answer)
        self.assertNotIn('Needs review',answer);self.assertNotIn('Withdrawal calculations:',answer)
        self.assertNotIn('Clear',answer)

    def test_legacy_recorded_status_alone_cannot_supply_an_absent_period(self):
        info=dcc.withdrawal_information(self.treatment(WithdrawalStatus='Recorded'))
        self.assertEqual(info['missing'],['withdrawal period not set'])

    def test_product_and_date_missing_are_named_individually(self):
        info=dcc.withdrawal_information(self.treatment(Product='',GivenAt='',MeatHoldUntil='12/31/2026'))
        self.assertEqual(info['missing'],['treatment date missing','product missing'])

    def test_saved_manual_end_date_does_not_require_a_review_certificate(self):
        info=dcc.withdrawal_information(self.treatment(VetMeatHoldUntil='1/24/2027',VetInstructions='',Veterinarian=''))
        self.assertEqual(info['meat_end'],'1/24/2027');self.assertEqual(info['missing'],[])

    def test_zero_day_period_still_needs_a_saved_end_date(self):
        info=dcc.withdrawal_information(self.treatment(LabelMeatDays='0'))
        self.assertEqual(info['missing'],['withdrawal end date not set'])

    def test_specific_route_issue_is_retained_without_a_blanket_treatment_warning(self):
        info=dcc.withdrawal_information(self.treatment(WithdrawalStatus='Withdrawal period not set for this route'))
        self.assertEqual(info['missing'],['withdrawal period not set for this route'])

    def test_optional_fields_remain_empty_and_the_original_record_is_unchanged(self):
        s=fixture();before=copy.deepcopy(s);h=dcc.history(s,s['tables']['animals'][1]);dcc.history_answer(h)
        self.assertEqual(s,before);self.assertEqual(h['treatments'][0]['WithdrawalStatus'],'Needs review')
        self.assertEqual(h['treatments'][0]['VetInstructions'],'')

    def test_history_groups_one_specific_missing_input_instead_of_repeating_per_row(self):
        s=fixture();t=self.treatment(TreatmentID='t2',Product='Second product');s['tables']['treatments'].append(t)
        answer=dcc.history_answer(dcc.history(s,s['tables']['animals'][1]))
        self.assertEqual(answer.count('Withdrawal period not set:'),1)
        self.assertIn('Recorded product, Second product.',answer)

    def test_model_rules_accept_ordinary_history_without_turning_it_into_new_treatment(self):
        self.assertIn('ordinary ranch treatment history',dcc.PATIENT_RULES)
        self.assertIn('Do not turn a',dcc.PATIENT_RULES)
        self.assertIn('before planning any new injection',dcc.PATIENT_RULES)


class AccessTests(unittest.TestCase):
    def test_persistent_source_config_and_environment_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'connection.json'
            p.write_text(json.dumps({'schema_version':1,'enabled':True,'sheet_id':'persistent-current-sheet-12345'}))
            with patch.dict(os.environ,{'DCC_RECORDS_CONFIG_FILE':str(p),'DCC_RECORDS_SHEET_ID':''}):
                self.assertEqual(dcc.configured_sheet_id(),'persistent-current-sheet-12345')
                p.write_text('{broken')
                with self.assertRaises(dcc.RecordsError):dcc.configured_sheet_id()
                with patch.dict(os.environ,{'DCC_RECORDS_SHEET_ID':'explicit-current-sheet-12345'}):
                    self.assertEqual(dcc.configured_sheet_id(),'explicit-current-sheet-12345')

    def test_anonymous_status_requires_signin_before_source_or_network(self):
        h=Mock()
        with patch.object(dcc,'configured_sheet_id',side_effect=AssertionError('must authenticate first')):
            with self.assertRaises(dcc.RecordsError) as e:dcc.read_snapshot(h,None)
        self.assertEqual(e.exception.status,401);h.get.assert_not_called()

    def http(self, bad=None):
        http=Mock();ranges=[]
        for key,(name,cols,required) in dcc.TABLES.items():
            headers=sorted(required)
            ranges.append({"values":[headers]})
        if bad=='schema':ranges[1]['values']=[["wrong header"]]
        http.get.side_effect=[Mock(ok=True,status_code=200,json=lambda:{"sub":"real","email":"real@example.com","email_verified":True}),
                              Mock(ok=bad!='403',status_code=403 if bad=='403' else 200,json=lambda:{"valueRanges":ranges})]
        return http

    def test_no_client_email_or_service_account_fallback(self):
        h=self.http()
        with self.assertRaises(dcc.RecordsError) as e:dcc.identity(h,None)
        self.assertEqual(e.exception.status,401);h.get.assert_not_called()

    @patch.dict(os.environ,{"DCC_RECORDS_SHEET_ID":"configured-current-sheet-12345"})
    def test_bearer_auth_and_read_only_batch_no_client_sheet(self):
        http=self.http();s=dcc.read_snapshot(http,"Bearer private-test-token")
        self.assertEqual(s["user"]["subject"],"real")
        self.assertIn("configured-current-sheet-12345",http.get.call_args.args[0])
        self.assertEqual(http.get.call_args.kwargs["headers"]["Authorization"],"Bearer private-test-token")
        http.post.assert_not_called()

    @patch.dict(os.environ,{"DCC_RECORDS_SHEET_ID":"configured-current-sheet-12345"})
    def test_denied_or_missing_tables_fail_closed(self):
        for bad in ('403','schema'):
            with self.assertRaises(dcc.RecordsError) as e:dcc.read_snapshot(self.http(bad),"Bearer test-token")
            self.assertIn(e.exception.status,(403,503))

    def test_unverified_identity_rejected(self):
        http=Mock();http.get.return_value=Mock(ok=True,status_code=200,json=lambda:{"sub":"spoofed","email_verified":False})
        with self.assertRaises(dcc.RecordsError):dcc.identity(http,"Bearer test-token")


class EndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi import HTTPException, Response
        from pydantic import BaseModel, Field
        tree=ast.parse(Path('herdmate_vet_api.py').read_text())
        wanted={'VetQuestion','VetAnswer','ask_vet','dcc_records_status','dcc_records_entry_health'}
        nodes=[n for n in tree.body if isinstance(n,(ast.ClassDef,ast.AsyncFunctionDef)) and n.name in wanted]
        for n in nodes:
            if hasattr(n,'decorator_list'):n.decorator_list=[]
        cls.ns={'Optional':__import__('typing').Optional,'BaseModel':BaseModel,'Field':Field,'Response':Response,
                'Header':lambda default:default,'HTTPException':HTTPException,'datetime':datetime,'os':os,
                'dcc_records':dcc,'http_requests':Mock(),'VET_SYSTEM_PROMPT':'system',
                'search_memory':Mock(return_value=[]),'search_knowledge':Mock(return_value=[]),
                'save_to_memory':Mock(),'CLAUDE_MODEL':'unchanged','claude':Mock(),
                'AnimalLookupUnavailable':RuntimeError,'find_animal':Mock(),'format_animal_context':Mock()}
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'endpoint','exec'),cls.ns)

    def run_ask(self,question='What did calf 0353 receive?',**kwargs):
        from fastapi import Response
        q=self.ns['VetQuestion'](question=question,records_mode='dcc21',**kwargs)
        self.ns['claude'].messages.create.return_value=types.SimpleNamespace(content=[types.SimpleNamespace(type='text',text='Historical entries only.')])
        with patch.object(dcc,'read_snapshot',return_value=fixture()):
            response=Response();answer=asyncio.run(self.ns['ask_vet'](q,response,'Bearer test'))
        return answer,response

    def test_ambiguous_is_no_model_call(self):
        self.ns['claude'].reset_mock();answer,response=self.run_ask(question='What did ear tag 149 receive?')
        self.ns['claude'].messages.create.assert_not_called()
        self.assertEqual(answer.records_status['status'],'clarification_required')
        self.assertEqual(response.headers['cache-control'],'no-store')

    def test_private_records_enter_prompt_never_legacy_memory(self):
        self.ns['save_to_memory'].reset_mock();self.ns['search_memory'].reset_mock()
        answer,_=self.run_ask(question='Calf 0353 is limping today. What do you think?',animal_lin='lin-calf',google_user_email='spoofed@example.com',herdmate_sheet_id='wrong-sheet')
        prompt=self.ns['claude'].messages.create.call_args.kwargs['system']
        self.assertIn('540',prompt);self.assertIn('Needs review',prompt)
        self.assertNotIn("Other animal's product",prompt)
        self.ns['save_to_memory'].assert_not_called();self.ns['search_memory'].assert_not_called()

    def test_legacy_ask_cannot_use_configured_private_sheet(self):
        from fastapi import HTTPException, Response
        q=self.ns['VetQuestion'](question='Calf 149 is limping',herdmate_sheet_id='private-current-sheet',tag_epc='149')
        self.ns['find_animal'].reset_mock()
        with patch.object(dcc,'configured_sheet_id',return_value='private-current-sheet'):
            with self.assertRaises(HTTPException) as e:asyncio.run(self.ns['ask_vet'](q,Response(),None))
        self.assertEqual(e.exception.status_code,401);self.ns['find_animal'].assert_not_called()

    def test_legacy_lookup_guard_runs_before_cache_and_service_token(self):
        tree=ast.parse(Path('herdmate_vet_api.py').read_text())
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='find_animal')
        ns={'dcc_records':dcc,'AnimalLookupUnavailable':RuntimeError,'get_cached_animal':Mock(),'get_service_token':Mock()}
        exec(compile(ast.Module(body=[fn],type_ignores=[]),'lookup','exec'),ns)
        with patch.object(dcc,'configured_sheet_id',return_value='private-current-sheet'):
            with self.assertRaises(RuntimeError):ns['find_animal']('private-current-sheet','149')
        ns['get_cached_animal'].assert_not_called();ns['get_service_token'].assert_not_called()

    def test_reported_old_page_question_never_calls_model_or_field_memory(self):
        from fastapi import Response
        for key in ['search_memory','search_knowledge','save_to_memory']:
            self.ns[key].reset_mock()
        self.ns['claude'].reset_mock()
        q=self.ns['VetQuestion'](question='What treatments and weights are recorded for calf 149?')
        answer=asyncio.run(self.ns['ask_vet'](q,Response(),None))
        self.assertEqual(answer.records_status['status'],'connection_required')
        self.assertIn('/dcc-vet.html',answer.answer);self.assertIn('do not need to repeat',answer.answer)
        self.assertEqual(answer.sources,[]);self.assertEqual(answer.similar_past_cases,[])
        for key in ['search_memory','search_knowledge','save_to_memory']:self.ns[key].assert_not_called()
        self.ns['claude'].messages.create.assert_not_called()

    def test_authenticated_history_question_returns_only_joined_records_without_model(self):
        from fastapi import Response
        self.ns['claude'].reset_mock();self.ns['save_to_memory'].reset_mock();self.ns['search_knowledge'].reset_mock()
        q=self.ns['VetQuestion'](question='What treatments and weights are recorded for calf 0353?',records_mode='dcc21',animal_lin='lin-calf')
        with patch.object(dcc,'read_snapshot',return_value=fixture()):
            answer=asyncio.run(self.ns['ask_vet'](q,Response(),'Bearer test'))
        self.assertEqual(answer.confidence,'record_snapshot');self.assertIn('540 lb',answer.answer)
        self.assertIn('route: Other',answer.answer);self.assertEqual(answer.sources,[])
        self.ns['claude'].messages.create.assert_not_called();self.ns['save_to_memory'].assert_not_called()
        self.ns['search_knowledge'].assert_not_called()

    def test_reported_short_lookup_returns_saved_facts_without_model_or_unrelated_sources(self):
        from fastapi import Response
        s=fixture()
        s['tables']['treatments']=[dict(s['tables']['treatments'][0],TreatmentID='tx-'+str(i),Product='Example product '+str(i)) for i in range(6)]
        before=copy.deepcopy(s)
        for question in ['0353','353','UHF 0353','What did calf 0353 receive?']:
            for key in ['search_knowledge','search_memory','save_to_memory']:self.ns[key].reset_mock()
            self.ns['claude'].reset_mock()
            q=self.ns['VetQuestion'](question=question,records_mode='dcc21',conversation_history=[{'role':'assistant','content':'Needs review. A solid weaning package. https://unrelated.invalid/pinkeye'}])
            with patch.object(dcc,'read_snapshot',return_value=s):
                response=Response();answer=asyncio.run(self.ns['ask_vet'](q,response,'Bearer test'))
            self.assertEqual(answer.confidence,'record_snapshot')
            self.assertTrue(answer.answer.startswith('DCC 2.1 — UHF 0353 • ear tag 149'))
            self.assertIn('540 lb',answer.answer);self.assertIn('12/10/2026',answer.answer)
            self.assertEqual(answer.records_status['counts']['treatments'],6)
            for i in range(6):self.assertIn('Example product '+str(i),answer.answer)
            self.assertEqual(answer.sources,[]);self.assertEqual(answer.similar_past_cases,[])
            for unwanted in ['Needs review','solid weaning package','full weaning protocol','https://','**','9-month-old']:
                self.assertNotIn(unwanted,answer.answer)
            self.assertIn('Withdrawal period not set:',answer.answer)
            self.assertEqual(response.headers['cache-control'],'no-store')
            self.ns['claude'].messages.create.assert_not_called()
            for key in ['search_knowledge','search_memory','save_to_memory']:self.ns[key].assert_not_called()
        self.assertEqual(s,before)

    def test_short_lookup_without_connection_cannot_fabricate_a_record(self):
        from fastapi import Response
        self.ns['claude'].reset_mock();self.ns['search_knowledge'].reset_mock()
        answer=asyncio.run(self.ns['ask_vet'](self.ns['VetQuestion'](question='0353'),Response(),None))
        self.assertEqual(answer.records_status['status'],'connection_required')
        self.assertEqual(answer.sources,[])
        self.ns['claude'].messages.create.assert_not_called();self.ns['search_knowledge'].assert_not_called()

    def test_photo_with_number_keeps_existing_clinical_path(self):
        self.ns['claude'].reset_mock()
        answer,_=self.run_ask(question='0353',image_base64='synthetic-image')
        self.ns['claude'].messages.create.assert_called_once()
        self.assertEqual(answer.records_status['animal']['LIN'],'lin-calf')

    def test_entry_health_shows_build_only_not_patient_data(self):
        from fastapi import Response
        r=Response();health=asyncio.run(self.ns['dcc_records_entry_health'](r))
        self.assertEqual(health['build'],'records-3');self.assertFalse(health['patient_data'])
        self.assertEqual(r.headers['cache-control'],'no-store');self.assertEqual(len(health),4)


if __name__=='__main__':unittest.main()

