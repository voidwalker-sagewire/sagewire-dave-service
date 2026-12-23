import asyncio
import unittest
from unittest.mock import patch
from dave_case_context import build_case_context
from dave_field_guidance import reported_emergency_reply, guarded_fallback
from dave_injection_boundary import injection_readiness,pending_plan_reply
from dave_evidence import EMERGENCY,coverage_references
from test_ask_endpoint import api

class ReleaseUrgencyTests(unittest.TestCase):
    def test_current_critical_report_is_retained_across_route_question(self):
        h=[{'role':'user','content':'Bull 529 is struggling to breathe.'}]
        c=build_case_context('Where should I put a shot in his neck?',h)
        self.assertIs(c['reported_emergency']['breathing_distress'],True)
        self.assertEqual(c['reported_emergency']['evidence'][0]['user_id'],'U1')
        c['injection_readiness']=injection_readiness(c)
        self.assertIsNone(pending_plan_reply('Where should I put a shot in his neck?',c))
        reply=reported_emergency_reply(c,{EMERGENCY:'E1'})
        self.assertTrue(reply['answer'].startswith('Contact an emergency veterinarian now.'))
        self.assertIn('Bull 529 is struggling to breathe',reply['answer'])
        self.assertEqual(reply['source_ids'],['E1'])

    def test_uncertainty_negation_questions_and_hypotheticals_are_not_reports(self):
        for q in ['Calf 807 is eating; I have not checked breathing or walking.',
                  'If he is struggling to breathe, what should I do?',
                  'Is he struggling to breathe?', 'Maybe he cannot get up.',
                  'Dave claimed he is struggling to breathe; I have not checked.',
                  'I did not say he cannot rise.',
                  "He isn't struggling to breathe.", 'He can get up.',
                  'He is not unable to rise.']:
            with self.subTest(q=q):
                c=build_case_context(q,[])
                self.assertIsNone(reported_emergency_reply(c,{EMERGENCY:'E1'}))

    def test_explicit_update_changes_only_the_reported_sign(self):
        c=build_case_context('He is breathing normally but he cannot rise.',[
            {'role':'user','content':'He is struggling to breathe.'}])
        self.assertIs(c['reported_emergency']['breathing_distress'],False)
        self.assertIs(c['reported_emergency']['unable_to_rise'],True)
        self.assertIn('he cannot rise',reported_emergency_reply(c,{})['answer'])

    def test_bad_plan_and_reassurance_fallbacks_cannot_downgrade_known_emergency(self):
        c=build_case_context('No injections yet.',[
            {'role':'user','content':'The bull is down and bloated and cannot rise.'}])
        for issue in ['unsupported_time_reassurance','unscoped_route_instruction','unconfirmed_injection_allocation']:
            text=guarded_fallback('',c,{EMERGENCY:'E1'},issues=[issue])['answer']
            self.assertIn('veterinarian now',text)
            self.assertNotIn('If so',text)
            self.assertNotIn('Which exact product',text)

    def test_real_endpoint_never_calls_model_before_explicit_emergency_contact(self):
        for current,history in [
            ('Where should I inject him?', [{'role':'user','content':'Bull 529 is struggling to breathe.'}]),
            ('Banamine injectable', [{'role':'user','content':'The calf cannot rise.'}]),
            ('No shot given.', [{'role':'user','content':'The bull is down and bloated.'}])]:
            with self.subTest(question=current),patch.object(api,'search_knowledge',return_value=[]) as search,patch.object(api,'search_memory',return_value=[]),patch.object(api,'save_to_memory'),patch.object(api.claude.messages,'create') as model:
                result=asyncio.run(api.ask_vet(api.VetQuestion(question=current,conversation_history=history)))
                self.assertIn('veterinarian now',result.answer)
                self.assertEqual(result.reply_origin,'guarded_reference')
                self.assertIn(EMERGENCY,result.sources)
                model.assert_not_called();search.assert_not_called()

    def test_unknown_urgency_has_evidence_without_inventing_distress(self):
        c=build_case_context('Calf 807 has a swollen knee and is eating. Breathing and walking unchecked.',[])
        self.assertIsNone(reported_emergency_reply(c,{}))
        self.assertTrue(any(m['source']==EMERGENCY for _,m in coverage_references(c)))

if __name__=='__main__':unittest.main()

class AuthenticatedUrgencyIntegrationTests(unittest.TestCase):
    def test_ambiguous_animal_selection_does_not_delay_emergency_contact(self):
        import dave_dcc_records as dcc
        from test_dcc_records import fixture
        from fastapi import Response
        with patch.object(dcc,'read_snapshot',return_value=fixture()),patch.object(api,'search_knowledge',return_value=[]) as search,patch.object(api,'search_memory') as memory,patch.object(api,'save_to_memory') as save,patch.object(api.claude.messages,'create') as model:
            q=api.VetQuestion(question='Ear tag 149: he cannot rise. Where should I inject?',records_mode='dcc21')
            result=asyncio.run(api.ask_vet(q,Response(),'Bearer test'))
            self.assertIn('veterinarian now',result.answer)
            self.assertEqual(result.records_status['status'],'not_selected')
            self.assertIsNone(result.animal_context)
            self.assertEqual(result.records_status['choices'],[])
            model.assert_not_called();memory.assert_not_called();save.assert_not_called();search.assert_not_called()
