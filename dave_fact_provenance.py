"""Keep dialogue context separate from evidence about an animal or operation.

Structural source isolation, not a semantic or veterinary correctness oracle.
No keyword blacklist decides what the user meant.
"""
import re


def clarification_context(question, history):
    """Retain questions only when an elliptical reply needs conversational context.

    Prior assistant assertions never become evidence. Even an earlier question
    can have a false premise; ambiguous confirmations must be clarified.
    """
    words = re.findall(r"\w+", question)
    elliptical = bool(re.fullmatch(
        r"\s*(?:yes|yeah|yep|no|nope|correct|right|that's right|that is right|"
        r"the (?:first|second|other) one|both|neither|same one|that one)\s*[.!]?\s*",
        question, re.I)) or bool(re.fullmatch(
        r"\s*\d+(?:\.\d+)?\s*(?:lb|pounds|kg|°?[FC])?\s*[.!]?\s*", question, re.I)) or (len(words) <= 4 and not re.search(r"\d", question))
    if (not elliptical or not history or not isinstance(history[-1], dict)
            or history[-1].get("role") != "assistant"):
        return None
    text = history[-1].get("content", "")
    if not isinstance(text, str):
        return None
    # Never retain the assertion before a question. Limit the retained context
    # to question sentences, not the entire prior treatment recommendation.
    questions = [m[1].strip().lstrip("*_>- `") for m in re.finditer(r"(?:^|(?<=[.!?\n]))\s*([^.!?\n]{1,400}\?)", text)]
    questions = [q for q in questions if re.match(
        r"(?:is|are|was|were|has|have|had|does|do|did|can|could|will|would|what|which|when|where|why|how|any)\b", q, re.I)]
    if not questions:
        return None
    return {"kind": "prior_assistant_questions_only_not_patient_evidence",
            "questions": questions[-3:], "ambiguous_confirmation": len(questions) != 1}


def user_reply_links(question, history):
    """Carry short user answers with their question context across later turns.

    Links are quoted dialogue evidence, not inferred patient-fact records. Keep
    ambiguous confirmations ambiguous and let subsequent user corrections win.
    """
    messages = [*history, {"role": "user", "content": question}]
    links, user_index = [], 0
    for index, message in enumerate(messages):
        if not isinstance(message, dict) or message.get("role") != "user":
            continue
        text = message.get("content")
        if not isinstance(text, str) or not text.strip():
            continue
        user_index += 1
        context = clarification_context(text.strip(), messages[:index])
        if context:
            links.append({"user_id": f"U{user_index}", "reply_quote": text.strip(),
                          "question_context": context})
    return links


def prior_user_report(document):
    """Extract only the user part of a recognized saved Q/A conversation.

    Unknown memory formats are omitted rather than treated as verified records.
    A saved question is still a historical report, never a current patient fact.
    """
    if not isinstance(document, str) or not document.startswith("Q: "):
        return None
    question, separator, _ = document[3:].partition("\nA: ")
    return question.strip() if separator and question.strip() else None


FACT_PROVENANCE_RULES = """
CASE FACT PROVENANCE:
Before making any assertion about this animal, this operation, an action already
performed or the rancher's intentions, find direct support in the quoted USER
OBSERVATION LEDGER or an explicitly identified current animal record. A topic,
a product name, a possible explanation or an earlier assistant suggestion is not
such support. References describe general knowledge and labels, not this patient's
findings, treatment history, facility access or plans.
Interpret the whole clause, its subject and its object. Figurative speech about
speaking, explaining or making a mistake is not a literal animal-treatment or
slaughter plan. Do not infer a plan from an isolated action word. Conversely,
retain an explicitly stated literal plan; do not discard it merely because the
same word can be figurative. Ask briefly if intent truly remains ambiguous.
Distinguish performed, proposed, hypothetical, negated and uncertain actions.
An undecided intention remains undecided: absence of a sale decision does not
establish keeping an animal, and absence of a keeping decision does not establish
selling it. Unknown, negated, proposed and confirmed states are distinct. Preserve
reported population totals literally; do not add or subtract the patient unless
the user's count explicitly establishes whether it includes that animal. A data
entry correction updates the stated value; it does not prove biological change.
A static report of thinness does not establish measured or ongoing weight loss.
Preserve relative dates as reported unless their calendar interpretation is clear;
ask before adding a more specific deadline that the user did not give.
Do not turn deworming into treatment failure or a recovery timeline when the
user has not supplied timing and response. Do not turn inability to bring cattle
to a chute into absence of a chute, or herd size into treated-animal count.
An explicit correction supersedes the earlier value only for the identified
animal and field. Retain the other animals' facts and preserve units. If animal
identity or what was corrected is unclear, ask rather than silently merging.
Earlier assistant statements have been excluded from model-facing history.
USER REPLY LINKS pair short user answers with their original question context,
including earlier confirmations when the current turn is longer. Read those links
on every turn: a reported sign does not disappear because a follow-up adds another
observation. One unambiguous user confirmation/denial can answer its linked question;
a question alone confirms nothing. Preserve that distinction and honor later user
corrections. A short confirmation may have PRIOR ASSISTANT QUESTIONS ONLY supplied for
reference resolution. These questions are not findings; their premises may be
wrong. If more than one question or an unsupported premise could be confirmed,
ask which observation the user is affirming rather than recording all of them.
Keep general possibilities explicitly conditional. Do not categorically rule
out an emergency or supply an exhaustive 'only if' list from incomplete remote
observations. State what is known, what remains uncertain and the supported next
step without adding reassurance that the available facts do not establish.
Before submitting, check every patient-specific clause against its actual user
or record source. Omit unsupported additions, including ones introduced by an
earlier assistant. This self-check and JSON validation do not certify clinical
correctness. Keep the answer focused on the current question.
"""



UNCERTAINTY_RESPONSE_RULES = """
RESPONSE REQUIREMENTS — PRODUCT, ACTION AND URGENCY:
Resolve three independent questions before drafting a recommendation:
1. PRODUCT: Is identity actually established by a readable label, current record,
or explicit user identification? A similar-sounding name is only a candidate.
Until confirmed, call it 'the unidentified product' or quote the user's wording.
Do not call it a vitamin, NSAID or antibiotic as a patient fact. Even a conditional
compatibility answer must not supply injection technique for that unknown product.
Ask for identification first; general references cannot identify this bottle.
2. ACTION: Has the user explicitly reported administration? 'If I gave', 'thinking
about', a suggested dose and a product clarification do not report a completed
shot. Ask 'Has any been given? If so, what amount and route?' Never ask 'How was
it given?' until administration is established. Once a completed treatment is
explicitly reported, retain it with its actual amount, route and timing; do not
keep asking whether it occurred. A correction changes only its stated field.
3. URGENCY: Separate observed emergency signs from missing assessment. Escalate
reported emergency signs immediately. Otherwise, do not say 'not an emergency',
'not an emergency dispatch', or give an exhaustive 'unless/only if' reassurance.
Say that urgency cannot be fully assessed remotely when important facts are
missing, give the supported next step, and ask the most relevant missing question.
Do not delay an emergency call to finish questions. Do not describe uncertain
urgency as an established emergency either.
Answer the current question first. Do not repeat the full product lesson or site
technique when the user asks only for a factual recap. Before submitting, remove
any clause or question that presupposes an unidentified product, an unreported
completed action, or an emergency exclusion unsupported by the assessment.
"""
