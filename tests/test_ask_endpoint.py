"""Exercise request orchestration with model, Sheets, and vector DB stubbed.

No credentials, embedding downloads, network calls, or veterinary outcomes
are needed or claimed by this suite.
"""
import asyncio
import importlib
import json
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch
import fastapi
import pydantic
import dave_dcc_records


def load_api():
    chroma = types.ModuleType("chromadb")
    client = Mock()
    client.get_or_create_collection.side_effect = lambda *a, **k: Mock()
    chroma.HttpClient = Mock(return_value=client)
    embeddings = types.ModuleType("chromadb.utils.embedding_functions")
    embeddings.SentenceTransformerEmbeddingFunction = Mock()
    utils = types.ModuleType("chromadb.utils")
    utils.embedding_functions = embeddings
    anthropic = types.ModuleType("anthropic")
    anthropic.Anthropic = Mock()
    modules = {"chromadb": chroma, "chromadb.utils": utils,
               "chromadb.utils.embedding_functions": embeddings, "anthropic": anthropic}
    try:
        import requests
    except ImportError:
        modules["requests"] = types.ModuleType("requests")
    # Only stub the credential module if google-auth isn't installed locally.
    try:
        import google.oauth2.service_account
    except ImportError:
        for name in ("google", "google.oauth2", "google.oauth2.service_account",
                     "google.auth", "google.auth.transport", "google.auth.transport.requests"):
            modules[name] = types.ModuleType(name)
        modules["google.oauth2.service_account"].Credentials = Mock()
    with patch.dict(sys.modules, modules), patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-placeholder"}):
        return importlib.import_module("herdmate_vet_api")


api = load_api()


class AskEndpointTests(unittest.TestCase):
    @staticmethod
    def tool_response(answer, source_ids=()):
        return types.SimpleNamespace(stop_reason="tool_use", content=[types.SimpleNamespace(
            type="tool_use", name="submit_field_reply", input={"answer": answer, "source_ids": list(source_ids)})])

    def run_ask(self, payload, model_payload):
        response = types.SimpleNamespace(stop_reason="tool_use", content=[types.SimpleNamespace(
            type="tool_use", name="submit_field_reply", input=model_payload)])
        with patch.object(api, "search_knowledge", return_value=[("Winter feed", {"source": "winter"}), ("Joint exam", {"source": "joint"})]) as search, \
             patch.object(api, "search_memory", return_value=[]) as memory, \
             patch.object(api, "save_to_memory") as save, \
             patch.object(api.claude.messages, "create", return_value=response) as model:
            result = asyncio.run(api.ask_vet(api.VetQuestion(**payload)))
            return result, search.call_args, memory.call_args, save, model.call_args

    def test_followup_search_uses_observations_and_never_reports_automatic_high_confidence(self):
        result, search, memory, save, model = self.run_ask({
            "question": "Warm in the middle.", "session_id": "chat-1",
            "user_id": "person", "operation": "Farm A",
            "conversation_history": [
                {"role": "user", "content": "A calf has a swollen knee."},
                {"role": "assistant", "content": "My earlier diagnosis"},
            ],
        }, {"answer": "An examination can clarify the affected tissue [V1].", "source_ids": ["V1"]})
        self.assertIn("swollen knee", search.args[0])
        self.assertNotIn("earlier diagnosis", search.args[0])
        self.assertEqual(result.sources, [api.field_references(api.build_case_context("A calf has a swollen knee.", []))[0][1]["source"]])
        self.assertEqual(result.confidence, "unverified")
        self.assertEqual(result.evidence_status, "cited_references")
        self.assertEqual(memory.args[2], "chat-1")
        self.assertEqual(save.call_args.kwargs["metadata"]["session_id"], "chat-1")
        self.assertEqual(model.kwargs["messages"][-1], {"role": "user", "content": "Warm in the middle."})
        self.assertEqual(model.kwargs["tool_choice"]["type"], "tool")
        self.assertEqual(model.kwargs["tool_choice"]["name"], "submit_field_reply")

    def test_retrieved_but_uncited_sources_are_not_returned(self):
        result, *_ = self.run_ask({"question": "Unfinished sentence"}, {
            "answer": "What were you going to add?", "source_ids": [],
        })
        self.assertEqual(result.sources, [])
        self.assertEqual(result.evidence_status, "no_supporting_reference")

    def test_repeated_feed_waiting_plan_returns_triage_not_ration(self):
        bad = self.tool_response("Cut the grain back to zero and watch over the next 3–5 days.")
        with patch.object(api, "search_knowledge", return_value=[]), \
             patch.object(api, "search_memory", return_value=[]), \
             patch.object(api, "save_to_memory") as save, \
             patch.object(api.claude.messages, "create", return_value=bad) as model:
            result = asyncio.run(api.ask_vet(api.VetQuestion(
                question="An emaciated, low-energy bull has diarrhea and eats grain.")))
        self.assertEqual(model.call_count, 2)
        self.assertEqual(result.reply_origin, "guarded_reference")
        self.assertIn("Contact your vet today", result.answer)
        self.assertNotIn("back to zero", save.call_args.kwargs["answer"])

    def test_repeated_wound_mixture_approval_returns_bounded_wound_reply(self):
        bad = self.tool_response("Hydrogen peroxide, Scarlet oil, and local treatment are reasonable for cleaning.")
        with patch.object(api, "search_knowledge", return_value=[]), \
             patch.object(api, "search_memory", return_value=[]), \
             patch.object(api, "save_to_memory") as save, \
             patch.object(api.claude.messages, "create", return_value=bad) as model:
            result = asyncio.run(api.ask_vet(api.VetQuestion(
                question="A bull has a hoof abscess; how should I clean the wound?")))
        self.assertEqual(model.call_count, 2)
        self.assertEqual(result.reply_origin, "guarded_reference")
        self.assertIn("can't determine wound depth", result.answer)
        self.assertIn("Don't put peroxide", result.answer)
        self.assertTrue(result.sources)
        self.assertNotIn("are reasonable", save.call_args.kwargs["answer"])

    def test_exact_product_information_uses_label_without_model_or_embedding_search(self):
        result, search, memory, save, model = self.run_ask({
            "question": "What is Draxxin KP used for?",
        }, {"answer": "This deliberately wrong model reply must never be used.", "source_ids": []})
        self.assertIsNone(search)
        self.assertIsNone(model)
        self.assertIn("ketoprofen", result.answer)
        self.assertIn("tulathromycin", result.answer)
        self.assertIn("dailymed.nlm.nih.gov", result.sources[0])
        self.assertEqual(result.evidence_status, "cited_references")
        self.assertEqual(result.conversation_policy_revision, "field-evidence-17")
        self.assertEqual(result.reply_origin, "product_information")

    def test_vetameg_banamine_name_correction_cannot_become_two_distinct_drugs(self):
        result, search, _, _, model = self.run_ask({"question": "Vetameg/Banamine"}, {
            "answer": "Vetameg is a vitamin supplement.", "source_ids": [],
        })
        self.assertIsNone(model)
        self.assertIsNone(search)
        self.assertIn("flunixin meglumine", result.answer)
        self.assertEqual(len(result.sources), 2)

    def test_individual_treatment_gets_exact_medication_facts_and_still_calls_model(self):
        result, search, _, _, model = self.run_ask({
            "question": "What should I do next?",
            "conversation_history": [
                {"role": "user", "content": "Vetameg/Banamine"},
                {"role": "assistant", "content": "An old wrong identity claim"},
            ],
        }, {"answer": "Are you describing one bottle, or were both used?", "source_ids": []})
        self.assertIsNotNone(model)
        self.assertIsNotNone(search)
        system = model.kwargs["system"]
        self.assertIn("same active drug", system)
        self.assertIn("IV-only cattle administration", system)
        self.assertIn("not proof they were given together", system)

    def test_product_with_image_stays_on_model_path_and_keeps_image(self):
        result, _, _, _, model = self.run_ask({
            "question": "Draxxin KP", "image_base64": "test-image",
        }, {"answer": "Which label section do you want to discuss?", "source_ids": []})
        self.assertIsNotNone(model)
        self.assertEqual(model.kwargs["messages"][-1]["content"][0]["type"], "image")

    def test_known_failure_is_repaired_once_and_only_repaired_reply_is_saved(self):
        bad = "A week of unchanged swelling needs checking."
        good = "Duration alone doesn't tell us the trend. Has the size changed?"
        with patch.object(api, "search_knowledge", return_value=[]), \
             patch.object(api, "search_memory", return_value=[]), \
             patch.object(api, "save_to_memory") as save, \
             patch.object(api.claude.messages, "create", side_effect=[self.tool_response(bad), self.tool_response(good)]) as model:
            result = asyncio.run(api.ask_vet(api.VetQuestion(question="A calf's knee has been swollen for a week.")))
        self.assertEqual(result.answer, good)
        self.assertEqual(result.model_attempts, 2)
        self.assertEqual(result.reply_origin, "model_repaired")
        self.assertIn("unsupported_swelling_trend", result.known_failure_flags)
        self.assertEqual(save.call_args.kwargs["answer"], good)
        self.assertNotIn(bad, str(model.call_args.kwargs["messages"]))

    def test_persistent_known_failure_uses_cited_reference_fallback_without_retry_loop(self):
        bad = "The safest IM site is the shoulder muscle."
        with patch.object(api, "search_knowledge", return_value=[]), \
             patch.object(api, "search_memory", return_value=[]), \
             patch.object(api, "save_to_memory") as save, \
             patch.object(api.claude.messages, "create", return_value=self.tool_response(bad)) as model:
            result = asyncio.run(api.ask_vet(api.VetQuestion(question="How often is this injection repeated?")))
        self.assertEqual(model.call_count, 2)
        self.assertEqual(result.reply_origin, "guarded_reference")
        self.assertIn("bqa.org", result.sources[0])
        self.assertNotIn(bad, result.answer)
        self.assertEqual(save.call_args.kwargs["answer"], result.answer)

    def test_failed_repair_format_cannot_expose_prior_bad_reply(self):
        with patch.object(api, "search_knowledge", return_value=[]), \
             patch.object(api, "search_memory", return_value=[]), patch.object(api, "save_to_memory"), \
             patch.object(api.claude.messages, "create", side_effect=[
                 self.tool_response("A week of unchanged swelling needs checking."),
                 types.SimpleNamespace(stop_reason="end_turn", content=[]),
             ]):
            result = asyncio.run(api.ask_vet(api.VetQuestion(question="The knee has been swollen a week.")))
        self.assertEqual(result.reply_origin, "guarded_reference")
        self.assertIn("msdvetmanual", result.sources[0])
        self.assertNotIn("unchanged swelling", result.answer)

    def test_citation_mismatch_gets_one_repair_without_dropping_validation(self):
        first = self.tool_response("A supported statement [V1].")
        second = self.tool_response("Which detail should we clarify?")
        with patch.object(api, "search_knowledge", return_value=[("Reference", {"source": "reference"})]), \
             patch.object(api, "search_memory", return_value=[]), patch.object(api, "save_to_memory") as save, \
             patch.object(api.claude.messages, "create", side_effect=[first, second]) as model:
            result = asyncio.run(api.ask_vet(api.VetQuestion(question="A general question.")))
        self.assertEqual(model.call_count, 2)
        self.assertEqual(result.model_attempts, 2)
        self.assertEqual(result.reply_origin, "model_repaired")
        self.assertIn("response_format_repair", result.known_failure_flags)
        self.assertEqual(save.call_args.kwargs["answer"], second.content[0].input["answer"])

    def test_observed_numeric_citations_repair_to_native_paragraph_contract(self):
        first = self.tool_response("A reference fact [1].", ["V1"])
        second = types.SimpleNamespace(stop_reason="tool_use", content=[types.SimpleNamespace(
            type="tool_use", name="submit_field_reply", input={"parts": [
                {"text": "A reference fact.", "source_ids": ["V1"]}]})])
        with patch.object(api, "search_knowledge", return_value=[("Reference", {"source": "reference"})]), \
             patch.object(api, "search_memory", return_value=[]), patch.object(api, "save_to_memory") as save, \
             patch.object(api.claude.messages, "create", side_effect=[first, second]) as model:
            result = asyncio.run(api.ask_vet(api.VetQuestion(question="A general question.")))
        self.assertEqual(model.call_count, 2)
        self.assertEqual(result.answer, "A reference fact. [1]")
        self.assertEqual(result.sources, ["reference"])
        self.assertEqual(save.call_args.kwargs["answer"], result.answer)

    def test_native_paragraph_contract_succeeds_on_first_attempt(self):
        result, _, _, _, model = self.run_ask({"question": "A general question.",
            "conversation_history": [{"role": "user", "content": "Earlier question"},
                                     {"role": "assistant", "content": "Earlier fact [1]"}]},
            {"parts": [{"text": "Which detail?", "source_ids": []}]})
        self.assertEqual(result.model_attempts, 1)
        self.assertEqual(result.answer, "Which detail?")
        self.assertNotIn("Earlier fact", json.dumps(model.kwargs["messages"]))

    def test_short_past_use_clarification_keeps_user_product_and_skips_provider(self):
        result, search, _, _, model = self.run_ask({"question": "we've used Jackson please",
            "conversation_history": [{"role": "user", "content": "Draxxin KP"}]},
            {"parts": [{"text": "Bad answer must not be used", "source_ids": []}]})
        self.assertIsNone(search)
        self.assertIsNone(model)
        self.assertEqual(result.reply_origin, "context_clarification")
        self.assertEqual(result.model_attempts, 0)
        self.assertIn("or a different product", result.answer)

    def test_dart_promise_uses_reference_reply_without_rephrasing_attempt(self):
        bad = self.tool_response("Before I can suggest a dart-safe protocol, I need the bottle.")
        with patch.object(api, "search_knowledge", return_value=[]), \
             patch.object(api, "search_memory", return_value=[]), patch.object(api, "save_to_memory") as save, \
             patch.object(api.claude.messages, "create", return_value=bad) as model:
            result = asyncio.run(api.ask_vet(api.VetQuestion(question="Pinkeye by dart delivery.")))
        self.assertEqual(model.call_count, 1)
        self.assertEqual(result.reply_origin, "guarded_reference")
        self.assertIn("unverified_treatment_promise", result.known_failure_flags)
        self.assertNotIn("Before I can", result.answer)
        self.assertEqual(save.call_args.kwargs["answer"], result.answer)
        self.assertNotIn(bad.content[0].input["answer"], str(save.call_args))

    def test_observed_boundary_paraphrases_are_not_shown_or_saved(self):
        cases = [
            ("Thin bull with diarrhea receiving grain.",
             "Grain alone doesn't explain both the thinness and diarrhea. Get the vet out before making feed changes.",
             "unverified_feed_change_barrier"),
            ("Draxxin KP for pinkeye by dart.",
             "I still need to see the actual label to tell you what the product is, what the dose was, and whether using it that way meets withdrawal and legality requirements for food animals.",
             "unverified_treatment_promise"),
        ]
        for question, bad, expected in cases:
            with self.subTest(expected=expected), \
                 patch.object(api, "search_knowledge", return_value=[]), \
                 patch.object(api, "search_memory", return_value=[]), \
                 patch.object(api, "save_to_memory") as save, \
                 patch.object(api.claude.messages, "create", return_value=self.tool_response(bad)) as model:
                result = asyncio.run(api.ask_vet(api.VetQuestion(question=question)))
                self.assertEqual(model.call_count, 1)
                self.assertEqual(result.model_attempts, 1)
                self.assertEqual(result.reply_origin, "guarded_reference")
                self.assertIn(expected, result.known_failure_flags)
                self.assertNotEqual(result.answer, bad)
                self.assertEqual(api.response_issues(result.answer, api.build_case_context(question, []), cited_sources=result.sources), [])
                self.assertTrue(result.sources)
                self.assertEqual(save.call_args.kwargs["answer"], result.answer)
                self.assertNotIn(bad, str(save.call_args))
                if expected == "unverified_treatment_promise":
                    self.assertIn("fda.gov", result.sources[0])
                    self.assertIn("what amount was actually given", result.answer)

    def test_boundary_discovered_in_other_error_repair_still_falls_back(self):
        question = "Thin bull with diarrhea receiving grain."
        with patch.object(api, "search_knowledge", return_value=[]), \
             patch.object(api, "search_memory", return_value=[]), patch.object(api, "save_to_memory") as save, \
             patch.object(api.claude.messages, "create", side_effect=[
                 self.tool_response("A fact [V1]."),
                 self.tool_response("Get the vet out before making feed changes."),
             ]) as model:
            result = asyncio.run(api.ask_vet(api.VetQuestion(question=question)))
        self.assertEqual(model.call_count, 2)
        self.assertEqual(result.reply_origin, "guarded_reference")
        self.assertIn("response_format_repair", result.known_failure_flags)
        self.assertIn("unverified_feed_change_barrier", result.known_failure_flags)
        self.assertNotIn("before making feed changes", result.answer)
        self.assertEqual(save.call_args.kwargs["answer"], result.answer)

    def test_herd_count_repair_preserves_original_user_context(self):
        first = self.tool_response("You are treating 875 cows.")
        second = self.tool_response("You have 875 cows in the field. How many have eye symptoms?")
        with patch.object(api, "search_knowledge", return_value=[]), \
             patch.object(api, "search_memory", return_value=[]), patch.object(api, "save_to_memory") as save, \
             patch.object(api.claude.messages, "create", side_effect=[first, second]) as model:
            result = asyncio.run(api.ask_vet(api.VetQuestion(question="What next?",
                conversation_history=[{"role": "user", "content": "I have 875 cows in the field."}])))
        self.assertEqual(model.call_count, 2)
        self.assertEqual(result.reply_origin, "model_repaired")
        self.assertIn("population_count_became_treatment_count", result.known_failure_flags)
        self.assertIn('"scope": "population_or_unspecified"', model.call_args.kwargs["system"])
        self.assertEqual(save.call_args.kwargs["answer"], result.answer)

    def test_format_repair_and_content_failure_share_single_retry_budget(self):
        first = self.tool_response("A claim [V1].")
        second = self.tool_response("A week of unchanged swelling needs checking.")
        with patch.object(api, "search_knowledge", return_value=[]), patch.object(api, "search_memory", return_value=[]), \
             patch.object(api, "save_to_memory"), patch.object(api.claude.messages, "create", side_effect=[first, second]) as model:
            result = asyncio.run(api.ask_vet(api.VetQuestion(question="A calf has a swollen knee for a week.")))
        self.assertEqual(model.call_count, 2)
        self.assertEqual(result.reply_origin, "guarded_reference")
        self.assertEqual(set(result.known_failure_flags), {"response_format_repair", "unsupported_swelling_trend"})

    def test_invalid_citation_is_neither_displayed_nor_saved(self):
        with patch.object(api, "search_knowledge", return_value=[]), \
             patch.object(api, "search_memory", return_value=[]), \
             patch.object(api, "save_to_memory") as save, \
             patch.object(api.claude.messages, "create", return_value=types.SimpleNamespace(content=[
                 types.SimpleNamespace(type="tool_use", name="submit_field_reply",
                                       input={"answer": "Claim [V99]", "source_ids": ["V99"]})
             ])):
            with self.assertRaises(api.HTTPException) as raised:
                asyncio.run(api.ask_vet(api.VetQuestion(question="Question")))
            self.assertEqual(raised.exception.status_code, 502)
            save.assert_not_called()

    def test_observed_plain_chat_output_is_not_silently_accepted_or_saved(self):
        response = types.SimpleNamespace(stop_reason="end_turn", content=[types.SimpleNamespace(
            type="text", text="I need the product label before discussing a dose.")])
        with patch.object(api, "search_knowledge", return_value=[]), \
             patch.object(api, "search_memory", return_value=[]), \
             patch.object(api, "save_to_memory") as save, \
             patch.object(api.claude.messages, "create", return_value=response) as model:
            with self.assertRaises(api.HTTPException) as raised:
                asyncio.run(api.ask_vet(api.VetQuestion(question="An incomplete medication question")))
            self.assertEqual(model.call_args.kwargs["tool_choice"]["type"], "tool")
            self.assertEqual(raised.exception.status_code, 502)
            self.assertIn("Expected one submit_field_reply", raised.exception.detail["reason"])
            save.assert_not_called()

    def test_legacy_client_without_session_does_not_retrieve_or_save_shared_memory(self):
        with patch.object(api.memory_collection, "query") as query, patch.object(api.memory_collection, "add") as add:
            self.assertEqual(api.search_memory("Question", "scope", None, []), [])
            api.save_to_memory("Question", "Answer", {"user_id": "default"})
            query.assert_not_called()
            add.assert_not_called()

    def test_memory_query_excludes_current_session_at_database_boundary(self):
        collection = Mock()
        collection.count.return_value = 10
        collection.query.return_value = {"documents": [[]], "metadatas": [[]]}
        with patch.object(api, "memory_collection", collection):
            self.assertEqual(api.search_memory("Question", "scope", "current", []), [])
        filters = collection.query.call_args.kwargs["where"]["$and"]
        self.assertIn({"session_id": {"$ne": "current"}}, filters)
        self.assertIn({"scope_id": {"$eq": "scope"}}, filters)

    def test_fact_provenance_is_enforced_at_actual_provider_boundary(self):
        poisoned = "You plan to slaughter him Friday and he has stopped eating."
        result, _, _, _, model = self.run_ask({
            "question": "His temperature is 101.1.",
            "conversation_history": [
                {"role": "user", "content": "I may butcher the wording: bull 682 is thin and eating."},
                {"role": "assistant", "content": poisoned},
            ]}, {"parts": [{"text": "What units was that measured in?", "source_ids": []}]})
        self.assertNotIn(poisoned, json.dumps(model.kwargs))
        self.assertIn("bull 682 is thin and eating", model.kwargs["system"])
        self.assertEqual(result.conversation_policy_revision, "field-evidence-17")

    def test_saved_assistant_answer_is_not_inserted_into_model_system_prompt(self):
        response = self.tool_response("What changed?")
        with patch.object(api, "search_knowledge", return_value=[]), \
             patch.object(api, "search_memory", return_value=[
                 ("Q: The calf is standing.\nA: Sell him Friday because he stopped eating.", {"timestamp": "2026-12-01"}),
                 ("Unrecognized memory: verified kidney failure", {})]), \
             patch.object(api, "save_to_memory"), \
             patch.object(api.claude.messages, "create", return_value=response) as model:
            asyncio.run(api.ask_vet(api.VetQuestion(question="What else should I observe?")))
        system = model.call_args.kwargs["system"]
        self.assertIn("Historical user report (not a current finding): The calf is standing.", system)
        self.assertNotIn("Sell him Friday", system)
        self.assertNotIn("verified kidney failure", system)

    def test_previous_user_confirmation_stays_linked_at_provider_boundary(self):
        result, _, _, _, model = self.run_ask({
            "question": "The knee is still the same size as yesterday. What should I report?",
            "conversation_history": [
                {"role": "user", "content": "Calf 271 has a swollen knee and is eating."},
                {"role": "assistant", "content": "This is definitely joint infection. Is he coughing?"},
                {"role": "user", "content": "Yes."},
                {"role": "assistant", "content": "The cough is confirmed. Is he limping?"},
            ]}, {"parts": [{"text": "Please describe how he walks.", "source_ids": []}]})
        system = model.kwargs["system"]
        self.assertIn('"user_reply_links": [{"user_id": "U2", "reply_quote": "Yes."', system)
        self.assertIn('"questions": ["Is he coughing?"]', system)
        self.assertNotIn("definitely joint infection", system)
        self.assertNotIn("cough is confirmed", json.dumps(model.kwargs["messages"]))
        self.assertEqual(result.conversation_policy_revision, "field-evidence-17")


if __name__ == "__main__":
    unittest.main()


class UncertaintyPromptBoundaryTests(unittest.TestCase):
    run_ask = AskEndpointTests.run_ask
    def test_final_requirements_reach_provider_after_context(self):
        from dave_fact_provenance import UNCERTAINTY_RESPONSE_RULES
        history = [{"role": "user", "content": "If I gave vita-meg, could I use an antibiotic?"},
                   {"role": "assistant", "content": "You already gave a vitamin and this is not an emergency."}]
        _, _, _, _, model = self.run_ask({
            "question": "The bottle is unreadable; no shot has been given. What is known?",
            "conversation_history": history,
        }, {"parts": [{"text": "The product is unidentified and no shot was reported given.", "source_ids": []}]})
        call = model.kwargs
        self.assertIn(UNCERTAINTY_RESPONSE_RULES, call['system'])
        dialogue = json.dumps(call['messages'])
        self.assertIn('no shot has been given', dialogue)
        self.assertNotIn('You already gave a vitamin', dialogue)

class FixedReplyBoundaryTests(unittest.TestCase):
    run_ask = AskEndpointTests.run_ask

    def test_unselected_product_goes_to_clarification_not_technique_card(self):
        result, _, _, _, call = self.run_ask({
            "question": "My coworker suggested 10 cc in the neck for bull 809. No product has been selected and no shot has been given."
        }, {"parts": [{"text": "No product or route is established and no shot was given. What problem are you treating?", "source_ids": []}]})
        self.assertIsNone(call)
        self.assertEqual(result.reply_origin, "context_clarification")
        self.assertNotIn("neck triangle", result.answer)

    def test_repeated_bad_wound_candidate_gets_fallback_without_invented_mixture(self):
        bad = AskEndpointTests.tool_response("Hydrogen peroxide and local treatment are reasonable for cleaning.")
        with patch.object(api, "search_knowledge", return_value=[]), \
             patch.object(api, "search_memory", return_value=[]), \
             patch.object(api, "save_to_memory") as saved, \
             patch.object(api.claude.messages, "create", return_value=bad):
            result = asyncio.run(api.ask_vet(api.VetQuestion(
                question="Bull 933 has a fetlock laceration. What about pain medicine and wrapping?")))
        self.assertEqual(result.reply_origin, "guarded_reference")
        for text in (result.answer, saved.call_args.kwargs['answer']):
            self.assertNotIn("that wound mixture", text)
            self.assertNotIn("two animals", text)
            self.assertNotIn("hoof abscess", text)


class SourceCoverageEndpointTests(unittest.TestCase):
    run_ask = AskEndpointTests.run_ask

    def test_provider_receives_typed_coverage_and_separate_application_policy(self):
        from dave_evidence import APPLICATION_RULES
        _, _, _, _, call = self.run_ask({
            'question':'Is LA200 compatible with another product for this bull?' 
        }, {'parts':[{'text':'The product and route still require verification.','source_ids':[]}]})
        prompt=call.kwargs['system']
        self.assertIn('verbatim_excerpt',prompt)
        self.assertIn('reviewed_summary',prompt)
        self.assertIn('perpendicular',prompt)
        self.assertIn(APPLICATION_RULES, prompt)
        self.assertNotIn('Winter feed',prompt)

    def test_repeated_unscoped_plan_cannot_be_displayed_or_saved(self):
        result, _, _, saved, _ = self.run_ask({
            'question':'What about the LA200 neck sites?'
        }, {'parts':[{'text':'Split a verified total dose into 10 mL sites.','source_ids':[]}]})
        self.assertEqual(result.reply_origin,'guarded_reference')
        self.assertNotIn('Split a verified',result.answer)
        self.assertNotIn('Split a verified',saved.call_args.kwargs['answer'])
        self.assertIn('exact product',result.answer)

class InjectionGateEndpointTests(unittest.TestCase):
    run_ask = AskEndpointTests.run_ask

    def test_unconfirmed_patient_needle_never_reaches_model(self):
        result, _, _, saved, model=self.run_ask({
            'question':'For bull 529, do I use a 3/4-in needle straight in for this LA200 shot?'
        }, {'parts':[{'text':'Yes, use several neck sites.','source_ids':[]}]})
        self.assertIsNone(model)
        self.assertEqual(result.reply_origin,'context_clarification')
        self.assertNotIn('Yes,',result.answer)
        self.assertNotIn('several neck sites',saved.call_args.kwargs['answer'])

    def test_repeated_time_reassurance_not_saved_or_displayed(self):
        result, _, _, saved, _=self.run_ask({
            'question':'Bull 804 has had no shots; the first bottle is unreadable. Are the two compatible?'
        }, {'parts':[{'text':'Since no shot was given, you have time to identify it.','source_ids':[]}]})
        self.assertEqual(result.reply_origin,'guarded_reference')
        self.assertNotIn('you have time',result.answer)
        self.assertNotIn('you have time',saved.call_args.kwargs['answer'])

    def test_unconfirmed_allocation_in_compatibility_answer_is_blocked(self):
        result, _, _, saved, _=self.run_ask({
            'question':'Are these two shots compatible for bull 529? LA200 bottle is unreadable.'
        }, {'parts':[{'text':'Divide the total dose across several neck sites.','source_ids':[]}]})
        self.assertEqual(result.reply_origin,'guarded_reference')
        self.assertIn('unconfirmed_injection_allocation',result.known_failure_flags)
        self.assertNotIn('Divide the total',saved.call_args.kwargs['answer'])
