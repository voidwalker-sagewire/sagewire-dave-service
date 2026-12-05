# Field evidence and conversation — field-evidence-8

Status: draft; production unchanged. Observed citation failure diagnosed; live replay pending.

## Latest live replay

The December 4 morning field-evidence-6 replay produced 48 accepted replies and
one request error across 49 attempted turns. Pinkeye-pressure turn 14 failed
its citation contract after both model attempts; turns 15–17 were not reached.
The one accepted flagged turn was ankle-wound turn 2: a wound-air rule was
repaired. It was not the request error. All eight cases were started, not all
52 turns completed. Clinical passes remain unassigned.

The complete compact packet passed gzip CRC/JSON validation; all seven source
hashes matched the tested commit a2cd758928cd4dcf103a19941e4f8afbac3f5ceb.
The compact packet excludes the full supplied-passage catalog; reviewing actual
answers and selected primary references is not a complete semantic evidence audit.

Thin-bull triage now consistently calls for veterinary assessment today, without
a replacement ration/waiting experiment or false steroid-appetite rationale.
Systemic pinkeye facts, neck/site-volume distinctions and the universal cc-dose
answer remain improved. Remaining problems include feed/block safety reassurance,
unscoped surgical scrub, invented swelling history, repetitive questions and an
unsupported blanket written-approval requirement in the pressure conversation.
The final pressure turns remain untested.

## Candidate changes

- Narrow reference replies answer hay/block risk and peroxide-mixture questions
  without declaring current health, identifying block ingredients by colour,
  assessing missing photos, calculating doses or overriding an established
  down/bloated emergency. More involved questions retain the model path.
- Clarify surrounding-skin scrub versus wound surface cleaning. Extend narrow
  checks for the observed safe-situation paraphrase, unscoped scrub and a false
  attribution of swelling to the user. Retain uncertainty and user-only provenance.
- Avoid scolding dictated speech or converting BQA recommendations into an
  unverified legal mandate. Actual drug/animal/protocol restrictions still apply.
- Preserve the strict citation parser and shared two-call maximum unchanged.
  Do not infer or strip mismatched citations to manufacture a successful answer.
  The supplied turn-14 diagnostic showed display markers [1]/[2] paired with
  passage selections V1/V4. Never guess a mapping from those numbers.
- Native model output now uses paragraphs with text and explicit source_ids;
  the server derives inline markers from those selections before the existing
  supplied-reference validation and display numbering. Legacy internal replies
  retain their strict answer/source_ids parser. Old assistant citations are
  removed only from the provider history copy, because IDs are turn-local.
- Preserve a previously user-corrected drug name as a clarification candidate
  during noisy short past-use statements, without confirming the current bottle.
- Error rows now retain question/session identity. Private validation diagnostics
  retain the supplied reference evidence and exact request identity. Replay
  attaches only explicitly allowed rejection fields to the matching failed turn;
  rejected text is never a revised_response or conversation memory. Compact
  transfers retain this failure diagnostic for future debugging.

## Validation

119 local tests pass; compilation and whitespace checks pass. Tests include
positive/negative symptom/card routing, preservation of an existing emergency,
source-scoped cleanup advice, invented observations and diagnostic matching by
both session and question. Provider/Sheets/vector dependencies are stubbed.

This candidate has not had a new live-provider replay. Pattern checks are not
medical semantic validation. Independent veterinary review and new phrasing
coverage remain required. Keep this PR draft and production unchanged. The supplied private diagnostic was inspected; the next step is the same
52-turn isolated provider replay to exercise the new output contract. Private cases/results stay out
of this public repository.
