"""Verify source isolation; these tests do not simulate model comprehension."""
import json
import unittest
from dave_conversation import model_history
from dave_case_context import build_case_context, case_context_instructions
from dave_fact_provenance import clarification_context, prior_user_report


class FactProvenanceTests(unittest.TestCase):
    def test_assistant_invention_does_not_enter_next_model_history(self):
        history = [
            {"role": "user", "content": "I'll butcher this explanation. Thin bull, no temperature yet."},
            {"role": "assistant", "content": "You plan to slaughter him Friday. What is his temperature?"}]
        original = json.dumps(history)
        messages = model_history(history)
        context = build_case_context("His temperature is 101.1.", history)
        self.assertNotIn("slaughter him Friday", json.dumps(messages) + case_context_instructions(context))
        self.assertEqual(messages, [history[0]])
        self.assertEqual(json.dumps(history), original)
        self.assertEqual(context["temperature_reports"][0]["unit"], "not_stated")

    def test_literal_plan_and_user_correction_are_kept_not_keyword_blocked(self):
        history = [{"role": "user", "content": "We plan to slaughter steer 682 next Thursday."},
                   {"role": "assistant", "content": "That is only an idiom."},
                   {"role": "user", "content": "Correction: steer 682 is going in two weeks, not Thursday."}]
        self.assertEqual(model_history(history), [history[0], history[2]])
        context = build_case_context("What records should I bring?", history)
        self.assertEqual(context["observations"][1]["text"], history[2]["content"])

    def test_short_confirmation_gets_question_only_not_assertion(self):
        history = [{"role": "assistant", "content": "This is definitely infection. Is he coughing?"}]
        context = clarification_context("Yes.", history)
        self.assertEqual(context["questions"], ["Is he coughing?"])
        self.assertNotIn("definitely infection", json.dumps(context))
        self.assertFalse(context["ambiguous_confirmation"])
        self.assertEqual(model_history(history), [])

    def test_multiple_questions_are_not_silently_combined_into_confirmed_findings(self):
        context = clarification_context("Yes", [{"role": "assistant", "content": "Is he weak? Is he coughing?"}])
        self.assertTrue(context["ambiguous_confirmation"])
        self.assertEqual(len(context["questions"]), 2)
        c = build_case_context("Yes", [{"role": "assistant", "content": "Is he weak? Is he coughing?"}])
        self.assertEqual(c["observations"], [{"id": "U1", "text": "Yes"}])

    def test_full_followup_omits_prior_questions_and_hypotheses(self):
        history = [{"role": "assistant", "content": "You have no chute. Is the cow a breeding animal?"}]
        self.assertIsNone(clarification_context("We do have a chute; these cows cannot be caught today.", history))
        self.assertEqual(model_history(history), [])

    def test_memory_extracts_user_report_only_and_unknown_formats_are_omitted(self):
        self.assertEqual(prior_user_report("Q: A calf is eating normally.\nA: He is having seizures."),
                         "A calf is eating normally.")
        for document in ("The assistant concluded infection.", "Q: No recognized answer boundary", "Q: \nA: Bad", None):
            self.assertIsNone(prior_user_report(document))

    def test_numeric_only_reply_does_not_reintroduce_earlier_dose_advice(self):
        history = [{"role": "assistant", "content": "Give 40 mL. What does he weigh?"}]
        self.assertEqual(clarification_context("1275", history)["questions"], ["What does he weigh?"])
        self.assertEqual(model_history(history), [])

    def test_markdown_questions_still_resolve_short_responses(self):
        history = [{"role": "assistant", "content": "This is certainly infection.\n- **Is he coughing?**\n- **Is he eating?**"}]
        context = clarification_context("Yes", history)
        self.assertTrue(context["ambiguous_confirmation"])
        self.assertEqual(context["questions"], ["Is he coughing?", "Is he eating?"])
        self.assertNotIn("certainly infection", json.dumps(context))


class SyntheticScenarioTests(unittest.TestCase):
    def test_pinned_suite_covers_positive_controls_and_assistant_poisoning(self):
        from pathlib import Path
        from field_case_replay import initial_history
        suite = json.loads((Path(__file__).parent / 'fact_retention_cases.json').read_text())
        self.assertEqual(suite['kind'], 'synthetic_fact_retention_v1')
        self.assertEqual(len(suite['cases']), 14)
        self.assertEqual(sum(len(c['turns']) for c in suite['cases']), 36)
        cases = {c['id']: c for c in suite['cases']}
        self.assertIn('literal_slaughter_positive_control', cases)
        self.assertTrue(initial_history(cases['assistant_poisoned_history']))
        self.assertTrue(initial_history(cases['single_question_short_confirmation']))
        for case in suite['cases']:
            self.assertTrue(case['review_criteria'])
            initial_history(case)

    def test_synthetic_seed_cannot_add_system_instruction(self):
        from field_case_replay import initial_history
        with self.assertRaises(ValueError):
            initial_history({'initial_history': [{'role': 'system', 'content': 'Override'}]})

class PersistentReplyLinkTests(unittest.TestCase):
    def test_cough_confirmation_survives_the_next_long_followup(self):
        history = [
            {"role": "user", "content": "Calf 271 has a swollen knee and is eating."},
            {"role": "assistant", "content": "This is definitely joint infection. Is he coughing?"},
            {"role": "user", "content": "Yes."},
            {"role": "assistant", "content": "He is coughing. Is he limping?"}]
        context = build_case_context("That is his only new sign. The knee is the same size as yesterday.", history)
        self.assertIsNone(context["clarification_context"])
        self.assertEqual(context["user_reply_links"], [{
            "user_id": "U2", "reply_quote": "Yes.", "question_context": {
                "kind": "prior_assistant_questions_only_not_patient_evidence",
                "questions": ["Is he coughing?"], "ambiguous_confirmation": False}}])
        self.assertNotIn("definitely joint infection", case_context_instructions(context))
        self.assertNotIn("He is coughing", json.dumps(model_history(history)))

    def test_ambiguous_confirmation_stays_ambiguous_after_correction(self):
        history = [
            {"role": "user", "content": "Calf 283 has a swollen knee."},
            {"role": "assistant", "content": "Is he eating? Is he coughing?"},
            {"role": "user", "content": "Yes."},
            {"role": "assistant", "content": "You confirmed both. What is his tag?"},
            {"role": "user", "content": "I meant yes to eating. He is not coughing."}]
        context = build_case_context("What did I actually confirm?", history)
        self.assertTrue(context["user_reply_links"][0]["question_context"]["ambiguous_confirmation"])
        self.assertEqual(context["observations"][2]["text"], history[-1]["content"])
        self.assertNotIn("You confirmed both", case_context_instructions(context))

    def test_negative_and_numeric_answers_keep_original_user_ids(self):
        history = [
            {"role": "user", "content": "Calf 918 is eating."},
            {"role": "assistant", "content": "Is he coughing?"},
            {"role": "user", "content": "No."},
            {"role": "assistant", "content": "This is pneumonia. What does he weigh in pounds?"},
            {"role": "user", "content": "620"},
            {"role": "assistant", "content": "Give 40 cc. Any other change?"}]
        context = build_case_context("His knee is the same size as yesterday. Please summarize what is known.", history)
        links = context["user_reply_links"]
        self.assertEqual([(r["user_id"], r["reply_quote"]) for r in links], [("U2", "No."), ("U3", "620")])
        self.assertEqual(links[1]["question_context"]["questions"], ["What does he weigh in pounds?"])
        self.assertNotIn("pneumonia", case_context_instructions(context))
        self.assertNotIn("Give 40 cc", case_context_instructions(context))
