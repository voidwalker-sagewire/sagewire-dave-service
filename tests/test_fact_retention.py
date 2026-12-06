"""Scope and conditional-promise regressions, not clinical outcome tests."""
import unittest
from dave_case_context import build_case_context, response_issues
from dave_medications import past_use_clarification


class FactRetentionTests(unittest.TestCase):
    def context(self, *texts):
        return build_case_context(texts[-1], [{"role": "user", "content": s} for s in texts[:-1]])

    def test_population_is_not_treated_count_and_ai_does_not_supply_counts(self):
        c = build_case_context("What bottle?", [
            {"role": "user", "content": "I have 600 cows out in the field."},
            {"role": "assistant", "content": "You are treating 600 cows."},
            {"role": "user", "content": "We treated 2 cows."}])
        self.assertEqual([(e["value"], e["scope"]) for e in c["count_evidence"]],
                         [(600, "population_or_unspecified"), (2, "treated_count")])
        for bad in ("You're treating 600 head without handling.",
                    "Which product do you want to use on those 600 cows?",
                    "You are treating all 600 animals."):
            self.assertIn("population_count_became_treatment_count", response_issues(bad, c))
        for good in ("You have 600 cows; how many need treatment?", "You are treating 2 cows.",
                     "If you are treating 600 cows, confirm that with the vet."):
            self.assertNotIn("population_count_became_treatment_count", response_issues(good, c))

    def test_explicit_treatment_count_is_allowed_and_keeps_quote(self):
        c = self.context("I have 600 cows.", "We are treating all 600 cows.")
        self.assertEqual(c["count_evidence"][-1]["quote"], "We are treating all 600 cows")
        self.assertNotIn("population_count_became_treatment_count",
                         response_issues("You're treating 600 cows.", c))
        for uncertain in ("If we treated 600 cows tomorrow?", "Maybe we treated 600 cows.",
                          "Did we treat 600 cows?"):
            self.assertEqual(self.context(uncertain)["count_evidence"], [])

    def test_proposed_group_is_not_an_administered_count(self):
        c = self.context("I have 600 cows.", "We plan to treat all 600 cows.")
        self.assertEqual(c["count_evidence"][-1]["scope"], "proposed_treatment_group")
        self.assertNotIn("population_count_became_treatment_count",
                         response_issues("Which product do you want to use on those 600 cows?", c))
        self.assertIn("population_count_became_treatment_count",
                      response_issues("You are treating 600 cows.", c))
        mixed = self.context("I have 600 cows and we plan to treat 2 cows.")
        self.assertEqual([(e["value"], e["scope"]) for e in mixed["count_evidence"]],
                         [(600, "population_or_unspecified"), (2, "proposed_treatment_group")])
        proposed = self.context("Should we treat 2 cows?")
        self.assertEqual(proposed["count_evidence"][0]["scope"], "proposed_treatment_group")

    def test_conditional_promises_are_checked_even_with_no_user_dart_keyword(self):
        c = self.context("Pinkeye, dark delivery.")
        for bad in ("Before I can suggest a dart-safe protocol, I need the bottle.",
                    "I cannot recommend a safe dart protocol without the exact product.",
                    "Once I know the weight I can tell you what is safe and legal.",
                    "After you send the label I can determine whether a dart protocol makes sense.",
                    "I can provide a safe dart plan."):
            with self.subTest(bad=bad):
                self.assertIn("unverified_treatment_promise", response_issues(bad, c))
        for good in ("I cannot certify a safe dart protocol. A label alone cannot resolve delivery.",
                     "Once you send the label I can explain its labeled route; the vet must assess delivery.",
                     "Before treatment, ask your vet about the device and the animal."):
            self.assertNotIn("unverified_treatment_promise", response_issues(good, c))

    def test_missing_label_does_not_confirm_uncertain_generic_concentration(self):
        c = self.context("Here's a Farmcycline 300 I think is a generic. Here's a picture.")
        bad = "I don't see a photo. I can explain Farmcycline 300 (oxytetracycline 300 mg/mL)."
        self.assertIn("unverified_product_concentration", response_issues(bad, c))
        followup = build_case_context("What about its label?", [{"role": "user", "content": c["observations"][0]["text"]}])
        self.assertIn("unverified_product_concentration", response_issues(bad, followup))
        self.assertEqual(followup["uncertain_product_reports"][0]["user_id"], "U1")
        self.assertNotIn("unverified_product_concentration", response_issues(bad, c, image_present=True))
        self.assertNotIn("unverified_product_concentration", response_issues(
            "I cannot confirm Farmcycline 300 or its concentration without the label.", c))

    def test_past_use_fragment_clarifies_prior_user_name_without_confirming_bottle(self):
        history = [{"role": "user", "content": "Draxxin KP"},
                   {"role": "assistant", "content": "You actually own Banamine"}]
        for question in ("we've used Jackson please", "We've used that stuff", "I have used the other one"):
            c = build_case_context(question, history)
            reply = past_use_clarification(question, history, c)
            self.assertIn("Draxxin KP", reply["answer"])
            self.assertIn("or a different product", reply["answer"])
            self.assertNotIn("Banamine", reply["answer"])
            self.assertEqual(reply["source_ids"], [])
        for question in ("we've used it and he is weak", "we've used it and he is down", "we've used it can I give it again?",
                         "we've used 10 cc", "we've used it and it worked overnight", "we've used Draxxin KP"):
            self.assertIsNone(past_use_clarification(question, history, build_case_context(question, history)))
        self.assertIsNone(past_use_clarification("we've used that", history,
            build_case_context("we've used that", history), image_present=True))
        bloated = [*history, {"role": "user", "content": "The bull is bloated."}]
        self.assertIsNone(past_use_clarification("we've used that", bloated,
            build_case_context("we've used that", bloated)))
        emergency = [*history, {"role": "user", "content": "The bull is down and bloated."}]
        self.assertIsNone(past_use_clarification("we've used that", emergency,
            build_case_context("we've used that", emergency)))

    def test_unsourced_drug_selection_and_blanket_legality_do_not_pass(self):
        c = self.context("A hoof abscess and grain diarrhea.")
        self.assertIn("unsourced_treatment_instruction", response_issues(
            "Penicillin is a common choice for hoof abscesses.", c, cited_sources=[]))
        self.assertIn("blanket_extralabel_authorization", response_issues(
            "Off-label use is legal with vet oversight.", c))
        self.assertNotIn("blanket_extralabel_authorization", response_issues(
            "Certain extra-label uses are permitted under specific FDA conditions, not merely vet oversight.", c))
        self.assertIn("unverified_feed_change_barrier", response_issues(
            "Before you change his feed a vet must examine him.", c))

    def test_feed_barrier_rephrasings_do_not_escape_and_safe_planning_is_allowed(self):
        c = self.context("Thin bull with diarrhea, receiving grain.")
        for bad in ("Get the vet out before making feed changes.",
                    "Wait for the veterinarian before reducing the grain.",
                    "Do not change his feed until the vet arrives.",
                    "The veterinarian should see him before feed adjustments."):
            with self.subTest(bad=bad):
                self.assertIn("unverified_feed_change_barrier", response_issues(bad, c))
        for good in ("Do not wait for the vet before addressing a harmful feed exposure.",
                     "Call your vet to discuss long-term feeding changes before choosing a ration.",
                     "Call your vet before increasing grain in a future ration."):
            self.assertNotIn("unverified_feed_change_barrier", response_issues(good, c))
        self.assertIn("unsupported_causal_exclusion", response_issues(
            "Grain alone doesn't explain both the thinness and diarrhea.", c))

    def test_label_is_not_a_promise_to_establish_actual_use_compliance(self):
        c = self.context("Draxxin KP for pinkeye by dart.")
        for bad in (
            "I still need to see the actual label to tell you what the product is, what the dose was, and whether using it that way meets withdrawal and legality requirements for food animals.",
            "Once I have the label I can determine whether this treatment meets legal requirements.",
            "After you send the label I can verify if using it this way complies with withdrawal requirements."):
            with self.subTest(bad=bad):
                self.assertIn("unverified_treatment_promise", response_issues(bad, c))
        for good in ("Once I have the label I can explain its labeled withdrawal instructions.",
                     "A label cannot establish whether your actual off-label use meets legal conditions.",
                     "The label describes a regimen, not what amount you actually gave."):
            self.assertNotIn("unverified_treatment_promise", response_issues(good, c))
