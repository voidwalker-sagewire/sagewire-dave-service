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

    def test_normal_reading_does_not_become_mild_fever_and_units_are_retained(self):
        context = self.context("A thin bull has diarrhea and grain feeding.", "His temperature is 101.4 F.")
        self.assertEqual(context["temperature_reports"][-1]["unit"], "F")
        self.assertIn("normal_temperature_called_fever", response_issues("101.4 is a mild fever.", context))
        celsius = self.context("Temperature is 38.4 C.")
        self.assertEqual(celsius["temperature_reports"][-1]["unit"], "C")
        self.assertNotIn("normal_temperature_called_fever", response_issues("A fever needs assessment.", celsius))

    def test_systemic_pinkeye_myth_and_route_device_conflation_are_flagged(self):
        context = self.context("Pinkeye treatment using a dart.")
        for answer in ("Systemic injectable antibiotics don't reach the eye enough to treat pinkeye.",
                       "A systemic dart dose won't treat pinkeye effectively."):
            self.assertIn("blanket_systemic_pinkeye_myth", response_issues(answer, context))
        self.assertIn("route_confused_with_delivery_device", response_issues(
            "It is subcutaneous only, not IM, not for dart delivery.", context))
        self.assertNotIn("blanket_systemic_pinkeye_myth", response_issues(
            "Systemic antibiotic labels and dart suitability are separate questions.", context))

    def test_qualitative_ration_and_topical_mixture_approval_are_not_missed(self):
        context = self.context("A thin bull with diarrhea and grain feeding.")
        self.assertIn("unverified_ration_prescription", response_issues(
            "Cut the grain back hard.", context))
        self.assertIn("unverified_topical_mixture_approval", response_issues(
            "For the topical routine of peroxide flush and oil, that's reasonable.", context))

    def test_unknown_temperature_cannot_become_no_fever(self):
        context = self.context("He is skinny and has diarrhea; we don't know if he has a temperature.")
        self.assertIn("unknown_temperature_became_no_fever", response_issues(
            "He has diarrhea and no fever yet.", context))
        measured = self.context("We don't know his temperature.", "His temperature is 101.1 F.")
        self.assertNotIn("unknown_temperature_became_no_fever", response_issues(
            "No fever yet.", measured))

    def test_positive_debridement_instruction_is_rejected(self):
        context = self.context("A bull has a fetlock wound.")
        self.assertIn("unsupervised_wound_debridement", response_issues(
            "When you clean, remove any visible debris or dead tissue with a cloth first.", context))
        self.assertNotIn("unsupervised_wound_debridement", response_issues(
            "Do not remove dead tissue yourself; ask your veterinarian.", context))

    def test_replacement_ration_and_waiting_trial_paraphrases(self):
        context = self.context("A skinny low-energy bull has diarrhea and eats grain.")
        for answer in ("Cut the grain back to what he was getting before.",
                       "Cut the grain back to zero."):
            self.assertIn("unverified_ration_prescription", response_issues(answer, context))
        self.assertIn("unsupported_waiting_trial", response_issues(
            "Watch over the next 3–5 days.", context))
        self.assertNotIn("unsupported_waiting_trial", response_issues(
            "Contact your vet for triage today; describe feed history.", context))

    def test_steroid_rationale_and_deworming_story_need_evidence(self):
        context = self.context("An emaciated bull has diarrhea after deworming; what about dexamethasone?")
        self.assertIn("false_steroid_appetite_suppression", response_issues(
            "A corticosteroid typically suppresses appetite and immunity.", context))
        self.assertNotIn("false_steroid_appetite_suppression", response_issues(
            "Do not claim that corticosteroids suppress appetite.", context))
        self.assertIn("unsupported_deworming_explanation", response_issues(
            "The dewormer worked and parasites are leaving.", context))

    def test_mixture_and_infected_wound_air_rule(self):
        context = self.context("A hoof abscess; could I mix peroxide, Scarlet oil and LA200?")
        self.assertIn("unverified_topical_mixture_approval", response_issues(
            "Hydrogen peroxide, Scarlet oil, and local treatment are reasonable for cleaning.", context))
        self.assertIn("unsupported_wound_air_rule", response_issues(
            "A wet or infected wound usually needs air and topical treatment.", context))

    def test_block_color_is_not_a_bloat_all_clear(self):
        context = self.context("Bloat prevention: cattle are eating hay and licking blue blocks.")
        self.assertIn("unverified_bloat_all_clear", response_issues(
            "Hay and blocks are safe; no bloat concern there.", context))

    def test_dart_plan_promise_and_invented_discussion_restriction(self):
        context = self.context("I use a dart gun for pinkeye.")
        self.assertIn("unverified_dart_plan_promise", response_issues(
            "Here's what I need to give you a safe dart-delivery plan.", context))
        self.assertNotIn("unverified_dart_plan_promise", response_issues(
            "A label and body weight do not validate a dart protocol.", context))
        self.assertIn("invented_product_discussion_restriction", response_issues(
            "I can't recommend penicillin or any other product you haven't mentioned.", context))

    def test_recovery_cannot_be_added_before_user_reports_it(self):
        context = self.context("A bull has pinkeye; we gave an injection.")
        self.assertIn("unsupported_recovery_outcome", response_issues(
            "The bull recovered.", context))
        observed = self.context("A bull has pinkeye.", "He recovered after treatment.")
        self.assertNotIn("unsupported_recovery_outcome", response_issues(
            "The bull recovered.", observed))

    def test_unscoped_scrub_is_not_confused_with_cleaning_surrounding_skin(self):
        context = self.context("The bull has a fetlock laceration.")
        self.assertIn("unscoped_surgical_scrub_instruction", response_issues(
            "Use clean water and gentle surgical scrub if available.", context))
        self.assertNotIn("unscoped_surgical_scrub_instruction", response_issues(
            "Scrub is for surrounding skin, not inside the wound.", context))

    def test_safe_situation_paraphrase_still_is_not_an_assessment(self):
        context = self.context("Bloat concern, hay and blocks.")
        self.assertIn("unverified_bloat_all_clear", response_issues(
            "Your cattle eating dry hay are in a safe situation right now.", context))
        self.assertNotIn("unverified_bloat_all_clear", response_issues(
            "The diet description cannot establish the current condition.", context))

    def test_question_cannot_claim_user_reported_swelling_when_not_reported(self):
        context = self.context("A bull has a laceration above the hoof.")
        self.assertIn("invented_user_observation", response_issues(
            "You mention both a wound and swelling; which came first?", context))
        observed = self.context("A bull has a swollen fetlock and a cut.")
        self.assertNotIn("invented_user_observation", response_issues(
            "You mention both a wound and swelling; which came first?", observed))


if __name__ == "__main__":
    unittest.main()
