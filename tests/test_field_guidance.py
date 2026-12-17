import unittest
from dave_case_context import build_case_context
from dave_field_guidance import field_references, field_information_reply, BQA, BLOAT, LA200


class FieldGuidanceTests(unittest.TestCase):
    def reply(self, question, previous="We are discussing injections for cattle.", image=False):
        context = build_case_context(question, [{"role": "user", "content": previous}])
        references = field_references(context)
        ids = {meta["source"]: f"V{i}" for i, (_, meta) in enumerate(references, 1)}
        return field_information_reply(question, context, ids, image_present=image), references

    def test_explicit_general_im_question_keeps_reference_card(self):
        reply, references = self.reply("In general, where are routine cattle IM injections placed in the neck?")
        self.assertIn("both sides of the neck", reply["answer"])
        self.assertIn("10 mL per site", reply["answer"])
        self.assertIn("do not identify a product", reply["answer"])
        self.assertEqual(references[0][1]["source"], BQA)

    def test_patient_plans_and_missing_images_require_conversation_path(self):
        for question in (
            "Can I use both sides of the neck or the shoulder?",
            "Would 18 on each side of the neck and the rest in the shoulder work?",
            "My coworker suggested 10 cc in the neck for bull 809. No product has been selected and no shot has been given.",
            "Is here a good location?",
            "In general, should I inject this unknown product IM in his neck?",
        ):
            with self.subTest(question=question):
                self.assertIsNone(self.reply(question)[0])
        self.assertIsNone(self.reply("Is here a good location?", image=True)[0])

    def test_new_symptoms_darting_intervals_and_drug_combinations_are_not_technique_lookups(self):
        for text in ("His neck is swollen after the injection.", "How often do I inject into the neck?",
                     "Can I mix these in a shoulder shot?", "How much goes in the neck?",
                     "The bull cannot stand after I injected his neck.", "Could a dart go in the shoulder?",
                     "What about a horse shoulder?", "Banamine Transdermal in the neck?"):
            with self.subTest(text=text):
                self.assertIsNone(self.reply(text)[0])

    def test_ambiguous_tool_keeps_known_emergency_and_requests_equipment_name(self):
        reply, references = self.reply("We have a calving too; will it reach far enough?",
                                      previous="The bull is down and bloated.")
        self.assertIn("What equipment", reply["answer"])
        self.assertIn("emergency vet now", reply["answer"])
        self.assertNotIn("calving cow", reply["answer"])
        self.assertIn(BLOAT, [meta["source"] for _, meta in references])

    def test_generic_la200_does_not_become_confirmed_liquamycin_bottle(self):
        _, references = self.reply("Where on the neck?", previous="I have an LA200 bottle.")
        summary = next(doc for doc, meta in references if meta["source"] == LA200)
        self.assertIn("not proof", summary)

    def test_hay_and_block_reply_checks_symptoms_instead_of_declaring_safety(self):
        reply, _ = self.reply("They are licking blue blocks and eating dry hay.", previous="I am worried about bloat.")
        self.assertIn("don't tell me whether", reply["answer"])
        self.assertIn("ingredients", reply["answer"])
        self.assertNotIn("safe situation", reply["answer"])
        self.assertIsNone(self.reply("Bloated and breathing hard while eating hay and licking blocks.", previous="Bloat concern.")[0])
        self.assertIsNone(self.reply("Eating hay and licking blocks.", previous="The bull is down and bloated.")[0])

    def test_mixture_reference_is_not_a_dose_or_image_assessment(self):
        reply, _ = self.reply("Can I mix peroxide and Scarlet oil on the ankle wound?")
        self.assertIn("can't approve", reply["answer"])
        self.assertNotIn("hoof", reply["answer"])
        self.assertIsNone(self.reply("Can I mix peroxide and Scarlet oil on this wound?", image=True)[0])
        self.assertIsNone(self.reply("How much LA200 in ml should I give with peroxide and Scarlet oil on the wound?")[0])

    def test_universal_cc_question_is_answered_as_dose_not_needle_question(self):
        reply, _ = self.reply("So is a 12 cc intramuscular dose right for every animal?")
        self.assertTrue(reply["answer"].startswith("No"))
        self.assertIn("not a universal treatment dose", reply["answer"])
        self.assertNotIn("3/4-inch", reply["answer"])

    def test_short_site_followups_require_conversation_path(self):
        for q in ("Can I use both sides of the neck?", "Did you mean the front shoulder?",
                  "Should I put 22/22 in the neck and the rest in the shoulder?"):
            with self.subTest(question=q):
                self.assertIsNone(self.reply(q)[0])

    def test_fallbacks_do_not_turn_reference_topics_into_patient_facts(self):
        from dave_field_guidance import guarded_fallback, TRIODINE
        for question in ("Bull 933 has a fetlock laceration. What pain medicine?",
                         "What is Triodine-7?", "I am worried about bloat.",
                         "No product selected and no shot given. What route?"):
            context = build_case_context(question, [])
            references = field_references(context)
            ids = {meta["source"]: f"V{i}" for i, (_, meta) in enumerate(references, 1)}
            # Deliberately supply an unrelated retrieved label as a poisoning control.
            ids[TRIODINE] = "V99"
            reply = guarded_fallback(question, context, ids)["answer"]
            self.assertNotIn("the proposed mixture", reply)
            self.assertNotIn("that wound mixture", reply)
            self.assertNotIn("the hoof abscess", reply)
            self.assertNotIn("two animals", reply)
            self.assertNotIn("lick block", reply)

if __name__ == "__main__":
    unittest.main()
