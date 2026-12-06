import unittest
from dave_case_context import build_case_context
from dave_field_guidance import field_references, field_information_reply, BQA, BLOAT, LA200


class FieldGuidanceTests(unittest.TestCase):
    def reply(self, question, previous="We are discussing injections for cattle.", image=False):
        context = build_case_context(question, [{"role": "user", "content": previous}])
        references = field_references(context)
        ids = {meta["source"]: f"V{i}" for i, (_, meta) in enumerate(references, 1)}
        return field_information_reply(question, context, ids, image_present=image), references

    def test_neck_sites_and_dose_splitting_do_not_approve_total_dose(self):
        reply, references = self.reply("Can I use both sides of the neck or the shoulder?")
        self.assertIn("both sides of the neck", reply["answer"])
        self.assertRegex(reply["answer"], r"10 mL per[ -]site")
        self.assertIn("total dose can be divided", reply["answer"])
        self.assertIn("haven't verified the total dose", reply["answer"])
        self.assertEqual(references[0][1]["source"], BQA)

    def test_proposed_large_sites_get_limit_without_new_dose_arithmetic(self):
        reply, _ = self.reply("Would 18 on each side of the neck and the rest in the shoulder work?")
        self.assertRegex(reply["answer"], r"10 mL per[ -]site")
        self.assertNotIn("36 mL", reply["answer"])
        self.assertNotIn("give 18", reply["answer"].lower())

    def test_absent_image_is_not_approved_and_present_image_goes_to_model(self):
        reply, _ = self.reply("Is here a good location?")
        self.assertIn("don't have an image", reply["answer"])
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

    def test_neck_followups_answer_the_specific_site_and_volume_question(self):
        initial, _ = self.reply("Can I use both sides of the neck?")
        shoulder, _ = self.reply("Did you mean the front shoulder?")
        volume, _ = self.reply("Should I put 22/22 in the neck and the rest in the shoulder?")
        self.assertEqual(len({r["answer"] for r in (initial, shoulder, volume)}), 3)
        self.assertIn("22 mL", volume["answer"])
        self.assertIn("not the chest", shoulder["answer"])


if __name__ == "__main__":
    unittest.main()
