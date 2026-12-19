import unittest
from dave_case_context import build_case_context, response_issues
from dave_field_guidance import guarded_fallback
from dave_injection_boundary import injection_readiness, pending_plan_reply


class InjectionBoundaryTests(unittest.TestCase):
    def context(self, question, history=()):
        c=build_case_context(question,list(history));c['injection_readiness']=injection_readiness(c);return c

    def test_exact_failed_site_and_needle_questions_stop_without_allocating(self):
        history=[{'role':'user','content':'Bull 529 has a hoof problem. We are discussing LA200.'},
                 {'role':'assistant','content':'The product and route are confirmed, give 63 cc.'}]
        for q in ('20/20 each side leaves 23: shoulder?', 'Is here a good location?',
                  'For an intramuscular shot, do I use a 3/4-in needle and go straight in?',
                  "Can I reuse the neck since I can't use the shoulder?", 'How often do we give this amount?'):
            with self.subTest(q=q):
                c=self.context(q,history)
                reply=pending_plan_reply(q,c)
                self.assertIsNotNone(reply)
                self.assertNotIn('10 mL',reply['answer'])
                self.assertNotIn('give 63',reply['answer'])
                self.assertEqual(c['injection_readiness']['status'],'unverified')

    def test_explicit_paired_report_does_not_authorize_regimen_or_report_a_shot(self):
        q='The bottle label confirms Liquamycin LA-200 200 mg/mL. My vet prescribed SC for bull 529.'
        c=self.context(q)
        self.assertEqual(c['injection_readiness']['route'],'SC')
        self.assertFalse(c['injection_readiness']['regimen_authorized'])
        c=self.context('What about the neck?', [{'role':'user','content':q}])
        self.assertIsNone(pending_plan_reply('What about the neck?',c))

    def test_hypothetical_multiple_routes_conflict_and_corrections_never_unlock(self):
        for q in ('If the label confirms Liquamycin LA-200 200 mg/mL and my vet prescribed SC for bull 529?',
                  'The label says Banamine injectable. My vet prescribed IM for bull 529.',
                  'The label says Liquamycin LA-200 200 mg/mL: IM, SC or IV. My vet prescribed it for bull 529.'):
            self.assertEqual(self.context(q)['injection_readiness']['status'],'unverified')
        h=[{'role':'user','content':'The bottle label confirms Liquamycin LA-200 200 mg/mL. My vet prescribed SC for bull 529.'},
           {'role':'user','content':'Correction: it is a different bottle; the route is unknown.'}]
        self.assertIsNotNone(pending_plan_reply('What about the neck?',self.context('What about the neck?',h)))

    def test_route_update_invalidates_old_report_and_two_animals_do_not_share_it(self):
        h=[{'role':'user','content':'The bottle label confirms Liquamycin LA-200 200 mg/mL. My vet prescribed SC for bull 529.'}]
        self.assertEqual(self.context('I am thinking of IM instead.',h)['injection_readiness']['status'],'unverified')
        self.assertEqual(self.context('Bull 530 needs a shot too.',h)['injection_readiness']['status'],'unverified')

    def test_emergency_and_reaction_cannot_be_hidden_by_plan_gate(self):
        for q in ('Bull 529 cannot rise after an injection in the neck.', 'The neck is swollen after I injected him.'):
            self.assertIsNone(pending_plan_reply(q,self.context(q)))
        h=[{'role':'user','content':'The bull is down and bloated.'}]
        q='Where should I put a shot in his neck?'
        self.assertIsNone(pending_plan_reply(q,self.context(q,h)))

    def test_time_reassurance_is_rejected_and_fallback_adds_no_safe_wait(self):
        c=self.context('Bull 804 has had no shots; bottle unidentified.')
        bad='Since neither shot has been given, you have time to identify it.'
        issues=response_issues(bad,c)
        self.assertIn('unsupported_time_reassurance',issues)
        self.assertNotIn('unsupported_time_reassurance',response_issues(
            'No treatment does not mean you have time to wait.',c))
        reply=guarded_fallback('',c,{},issues=issues)['answer']
        self.assertNotIn('you have time',reply)
        self.assertIn('does not establish that waiting is safe',reply)
