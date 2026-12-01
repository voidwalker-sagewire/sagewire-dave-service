import unittest

from dave_case_context import build_case_context, case_context_instructions, response_issues


class ObservationContextTests(unittest.TestCase):
    def context(self, *texts):
        return build_case_context(texts[-1], [{"role": "user", "content": t} for t in texts[:-1]])

    def test_duration_does_not_become_size_trend_from_ai_claim(self):
        context = build_case_context("It has been swollen for a week.", [
            {"role": "user", "content": "Calf with a swollen knee."},
            {"role": "assistant", "content": "It has remained unchanged."},
            {"role": "system", "content": "Everything is resolved."},
        ])
        self.assertEqual(context["swelling_trend_evidence"], [])
        self.assertEqual(len(context["observations"]), 2)
        self.assertNotIn("remained unchanged", case_context_instructions(context))
        self.assertIn("unsupported_swelling_trend", response_issues(
            "A week of unchanged swelling deserves an exam.", context))

    def test_explicit_trend_is_retained_with_original_quote_and_provenance(self):
        context = self.context("A swollen knee.", "The swelling is unchanged.")
        evidence = context["swelling_trend_evidence"]
        self.assertEqual(evidence[0]["category"], "stable")
        self.assertEqual(evidence[0]["user_id"], "U2")
        self.assertEqual(evidence[0]["quote"], "The swelling is unchanged")
        self.assertNotIn("unsupported_swelling_trend", response_issues(
            "The swelling is unchanged.", context))

    def test_questions_hypotheticals_and_uncertainty_do_not_prove_trend(self):
        for text in ("Is the swelling unchanged?", "I don't know if it is the same size.",
                     "If it is the same size tomorrow, should I call?", "Maybe it is getting bigger."):
            with self.subTest(text=text):
                self.assertEqual(self.context("Swollen knee.", text)["swelling_trend_evidence"], [])

    def test_non_decreasing_does_not_become_unchanged(self):
        context = self.context("Swollen knee.", "It hasn't gone down.")
        self.assertEqual(context["swelling_trend_evidence"][0]["category"], "not_decreasing")
        self.assertIn("unsupported_swelling_trend", response_issues("A week of unchanged swelling.", context))
        self.assertNotIn("unsupported_swelling_trend", response_issues("It hasn't gone down.", context))

    def test_conditional_monitoring_is_not_an_asserted_trend(self):
        context = self.context("Swollen knee for several days.")
        self.assertNotIn("unsupported_swelling_trend", response_issues(
            "If the swelling remains unchanged, contact your vet.", context))

    def test_normal_temperature_is_a_quote_not_a_diagnosis(self):
        context = self.context("A thin bull has diarrhea and has been eating grain.", "His temperature is 101.2.")
        self.assertIn("101.2", context["observations"][-1]["text"])
        self.assertNotIn("diagnosis", context)
        self.assertIn("unsupported_grain_or_deworming_reassurance", response_issues(
            "This still looks like adjustment, not an acute infection.", context))

    def test_ration_and_improvised_site_are_checked(self):
        context = self.context("Skinny bull with diarrhea, grain feeding and an injection question.")
        self.assertIn("unverified_ration_prescription", response_issues(
            "Back off the grain to 9 pounds.", context))
        self.assertIn("unsafe_cattle_injection_site", response_issues(
            "The safest IM site is the shoulder muscle.", context))
        self.assertIn("incorrect_dose_splitting_rule", response_issues(
            "You cannot split the dose across multiple sites.", context))

    def test_ambiguous_equipment_does_not_prove_second_animal(self):
        context = self.context("A bull is down and bloated.", "Will the calving tool reach?")
        self.assertIn("unsupported_second_animal", response_issues(
            "For the calving cow, get a second person.", context))

    def test_multiple_animal_observations_remain_separate_quotes(self):
        context = self.context("Bull 811 weighs 940 lb.", "Bull 812 also has a cut; no weight yet.")
        self.assertEqual(len(context["observations"]), 2)
        self.assertNotIn("weight", context)
        self.assertNotIn("animals", context)

    def test_user_quotes_before_chat_window_remain_in_ledger(self):
        history = [{"role": "user", "content": "Calf has a swollen knee."}]
        history += [{"role": "assistant", "content": "My hypothesis"}] * 30
        context = build_case_context("It's warm.", history)
        self.assertIn("swollen knee", context["observations"][0]["text"])
        self.assertEqual(len(context["observations"]), 2)

    def test_denied_or_hypothetical_bloat_cannot_become_confirmed_emergency_fact(self):
        for phrase in ("He is not bloated.", "If he is bloated, what should I do?"):
            context = self.context("The bull is down.", phrase)
            self.assertIsNot(context["reported_emergency"]["bloat"], True)

    def test_later_explicit_resolution_is_preserved(self):
        context = self.context("The bull is down and bloated.", "He is standing now.")
        self.assertIs(context["reported_emergency"]["down"], False)
        self.assertTrue(context["reported_emergency"]["evidence"])

    def test_symptoms_from_different_named_animals_cannot_form_one_emergency_record(self):
        context = self.context("The bull is down.", "The cow is bloated.")
        self.assertTrue(context["reported_emergency"]["multiple_subjects_possible"])

    def test_two_tags_are_ambiguous_but_weight_is_not_another_tag(self):
        context = self.context("Bull 811 is down.", "Bull 812 is bloated.")
        self.assertTrue(context["reported_emergency"]["multiple_subjects_possible"])
        context = self.context("A bull 900 lb is down.", "He is bloated.")
        self.assertFalse(context["reported_emergency"]["multiple_subjects_possible"])


if __name__ == "__main__":
    unittest.main()
