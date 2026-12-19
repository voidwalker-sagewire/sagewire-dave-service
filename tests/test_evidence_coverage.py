import json
import unittest
from dave_case_context import build_case_context, response_issues
from dave_field_guidance import field_references, guarded_fallback, BQA, LA200
from dave_evidence import coverage_references, select_evidence, reference_header, EMERGENCY


class EvidenceCoverageTests(unittest.TestCase):
    def test_needle_source_supplied_with_types_and_conditions(self):
        c = build_case_context('For a cattle IM shot, does a 3/4-inch needle go straight in?', [])
        rows = coverage_references(c)
        bqa = [(d,m) for d,m in rows if m['source'] == BQA]
        self.assertEqual({m['representation'] for _,m in bqa}, {'verbatim_excerpt','reviewed_summary'})
        self.assertTrue(any('perpendicular' in d and 'route' in d for d,_ in bqa))
        self.assertTrue(all(m['conditions'] and m['locator'] for _,m in bqa))
        self.assertIn('representation', json.loads(reference_header(bqa[0][1])))

    def test_label_scope_does_not_treat_im_limit_as_iv_instructions(self):
        c = build_case_context('What about LA200 neck sites?', [])
        text = ' '.join(d for d,m in coverage_references(c) if m['source'] == LA200)
        self.assertIn('intravenous', text)
        self.assertIn('not an instruction to split an IV dose', text)
        self.assertIn('does not establish', text)

    def test_focused_retrieval_excludes_known_noise_not_all_external_evidence(self):
        c = build_case_context('Bull has a fetlock wound; pain medicine?', [])
        checked = field_references(c)
        relevant_url = checked[0][1]['source']
        kept, selection = select_evidence(c, checked, [
            ('Pregnant heifer management', {'source':'https://beef.unl.edu/heifers'}),
            ('Wound cleaning details', {'source': relevant_url})])
        self.assertEqual(selection['excluded_retrieved_chunks'],1)
        self.assertTrue(any(d == 'Wound cleaning details' for d,m in kept))
        self.assertFalse(any('Pregnant heifer' in d for d,m in kept))
        self.assertTrue(any(m['representation']=='retrieved_excerpt_unverified' for d,m in kept))

    def test_unknown_topic_keeps_retrieval_and_marks_it_unverified(self):
        c = build_case_context('What about mineral intake?', [])
        rows, selection = select_evidence(c, [], [('New mineral source',{'source':'mineral'})])
        self.assertFalse(selection['focused_source_allowlist'])
        self.assertEqual(rows[0][1]['representation'],'retrieved_excerpt_unverified')

    def test_urgency_input_has_dedicated_evidence_not_just_knee_summary(self):
        c=build_case_context('Calf has a swollen knee, breathing has not been checked.',[])
        rows=coverage_references(c)
        self.assertTrue(any(m['source']==EMERGENCY and 'immediate' in d for d,m in rows))
        self.assertTrue(any('does not establish' in d for d,m in rows if m['source']==EMERGENCY))

    def test_frozen_failure_wording_is_flagged_and_fallback_stays_conditional(self):
        c=build_case_context('LA200 neck sites for a swollen knee?',[])
        bad=['BQA guidance places injections in the neck triangle.',
             'Split a verified total dose into 10 mL sites.',
             "If the calf is breathing hard or can't get up, call your vet today."]
        for text in bad:
            with self.subTest(text=text):
                issues=response_issues(text,c)
                self.assertTrue(issues)
                rows,_=select_evidence(c,field_references(c),[])
                ids={m['source']:f'V{i}' for i,(_,m) in enumerate(rows,1)}
                reply=guarded_fallback('',c,ids,issues=issues)['answer']
                self.assertNotIn('split a verified',reply.lower())
                if 'vague_emergency_timing' in issues:self.assertIn('immediately',reply)
        self.assertNotIn('unscoped_route_instruction',response_issues(
            'For a product verified for IM use, split the dose into appropriate IM sites.',c))
