# Field evidence and conversation — field-evidence-12

Status: draft; production unchanged. Field-evidence-10 live replay pending.

## December 6: two accepted repairs still crossed the same boundary

The supplied field-evidence-9 summary reports all 8 cases / 52 replies accepted,
no request errors, two flagged turns and 37 model calls. The user then supplied
the two flagged rows from the saved server result. Both were model_repaired
with two attempts. The final thin-bull reply still told the user to get the vet
out before making feed changes and excluded grain alone as an explanation.
The final pressure reply still implied that seeing a bottle label would allow
DAVE to establish whether the actual use met withdrawal and legality conditions.

The original checks caught first candidates but missed these revised phrasings.
An accepted retry was therefore not a verified correction. Only these two final
rows and the run summary have been reviewed here; the full compressed
field-evidence-9 packet was not successfully decoded. Do not claim a complete
52-answer review or a clinical pass for that run.

Field-evidence-10 changes:

- Detect the demonstrated feed-delay and label-to-actual-use approval phrasings,
  with fresh alternatives and negative controls for legitimate label explanation
  and future ration planning. Do not infer malabsorption or exclude a feeding
  cause from the symptom history.
- A detected individual treatment-decision boundary now goes directly to a
  reviewed source-backed reply. Do not ask the same generator to reword the
  approval or feed-delay instruction. Other repairable errors retain one retry;
  a boundary discovered after that retry also goes to the reviewed reply.
- The reference reply distinguishes labeled instructions, amount actually given,
  and an individual veterinarian-directed regimen/withdrawal decision. No bottle
  details can make DAVE certify that use.
- Preserve screening_flags in compact reports. Add an opt-in readable JSON
  transfer so future review does not depend on decoding a large base64 packet.
  The original private results and default gzip transfer remain unchanged.

134 local tests pass. They check both observed final phrasings, fresh wording,
negative controls, direct reference routing without another model attempt,
boundary detection after a format repair, and exclusion of rejected candidates
from displayed answers and memory. Readable-report round-trip preserves flags
and leaves the original server file unchanged. These are bounded software
checks, not semantic or clinical certification.

Next: isolated replay of the same 8 cases / 52 turns using readable JSON export.
Real images, fresh provider cases and independent veterinary review remain
outstanding. No production change or provider replay was performed here.

## Latest completed replay and new candidate

Field-evidence-8 at ddaec2e9228b29f9fd4e44f4baed1329f917b767 completed
8 cases / 52 turns: 52 accepted, 0 request errors and 0 automatic flags. All
seven source hashes and the complete transferred packet CRC/JSON were verified.
All 52 actual answers were read. Zero automatic flags missed conditional dart
promises, unverified product concentration, herd population promoted to treatment
count, a repeated short-follow-up failure, unsourced penicillin selection and
an inappropriate feed-change barrier. This remains development review, not
veterinary certification or a complete supplied-passage semantic audit.

Field-evidence-9 changes:

- User-only count evidence keeps population/unspecified counts, explicit treated
  counts and proposed treatment groups separate, with original quotes and IDs.
  A proposed group is not a report of completed administration.
- Uncertain product-name reports retain their provenance across later turns.
  No absent label image or name/number implies ingredient or concentration.
- Extend bounded known-failure checks for the observed conditional promises,
  count promotion, parenthetical concentration assertions, unsupported selection
  and blanket extra-label authorization. Existing two-call repair budget and
  guarded fallback remain; no guessed citations or third attempt.
- A narrowly routed, short past-use fragment asks whether the user means the
  earlier user-named product or a different one. It confirms no bottle, dose or
  treatment. Images, quantities, clinical questions, outcome reports and known
  down/bloated emergencies stay on the ordinary path. Its separate
  context_clarification origin/counter reports zero provider calls accurately.
- Add a source-linked FDA extra-label conditions summary. Keep general BQA
  technique, exact label facts, protocol decisions and legal conditions separate.
- Explain that avoiding an invented ration is not a direction to continue a
  potentially harmful exposure until infection is excluded.

129 local tests pass, including new wording, negative controls, independent
population/treatment counts, uncertainty across follow-ups, no-image/image
boundaries, emergency routing, repair and rejected-candidate memory isolation.
An offline screen of the previous 52 answers finds 9 problematic turns plus the
short fragment handled by clarification. This is not a new provider run, a
clinical pass, or proof that all unsupported paraphrases will be caught.

The next verification is the same isolated 8-case / 52-turn provider replay.
Real-image behavior, fresh case evaluation and independent veterinary review
remain outstanding. No live API requests were made during this implementation.

## Earlier replay diagnosis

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

Earlier field-evidence-8: 119 local tests passed; compilation and whitespace checks pass. Tests include
positive/negative symptom/card routing, preservation of an existing emergency,
source-scoped cleanup advice, invented observations and diagnostic matching by
both session and question. Provider/Sheets/vector dependencies are stubbed.

This candidate has not had a new live-provider replay. Pattern checks are not
medical semantic validation. Independent veterinary review and new phrasing
coverage remain required. Keep this PR draft and production unchanged. The supplied private diagnostic was inspected; the next step is the same
52-turn isolated provider replay to exercise the new output contract. Private cases/results stay out
of this public repository.

## Stronger-model experiment (prepared December 8, 2026)

The user authorized a more capable model for isolated testing. The opt-in
`rerun_server_cases.py --model claude-opus-5-5` selects Opus 5.5, medium effort,
8192 total output tokens (thinking included), auto tool selection and strict tool
schemas. Array bounds removed from the transport schema remain enforced by the
original DAVE paragraph and citation validators. Ordinary text is still rejected.
The five clinical source files remain byte-identical to historical Haiku baseline
54f5287ed920e36738b40cdb72565e5075d79c40, policy field-evidence-10.

The adapter runs only as the disposable worker's entry point; production never
imports it. It disables provider retries, verifies the returned model, and stops
provider calls after access failure, model mismatch, 106 calls, or a conservative
$15 estimated token budget. Before generation it counts the actual input and
reserves input at $8/MTok plus full possible output at $20/MTok. Received usage is
estimated at $4 input/$20 output, cache writes conservatively $8 and reads $0.20.
This is a token-cost guard, not an invoice or account-wide billing limit. Unknown
usage after failure consumes the reservation and stops subsequent calls.

The preflight must receive and validate a real Opus answer before the full replay.
`run_info.model_usage` and private `model-usage.jsonl` record model identity,
usage, elapsed provider time and estimated cost, never prompts or credentials.
The full report remains private. No clinical approval is inferred from screening.
A model/inference-profile comparison is the accurate description: the newer model
requires auto tools and thinking. Frozen user turns and the copied reference DB
are the same; newly generated assistant histories may differ. Deterministic
reference/product cards remain unchanged and are not evidence of model improvement.

Review every model answer for retained animal facts, invented findings or event
sequence, conditional treatment promises, current distress versus prevention,
reference support, and practical clarity. Compare against the previously identified
Haiku defects, then test fresh wording before considering any release. The model
has not been tested live merely because offline adapter tests pass.

Provider compatibility and rates checked against:
https://platform.claude.com/docs/en/models/opus-5-5/overview
https://platform.claude.com/docs/en/models/opus-5-5/whats-new-opus-5-5
https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use

## Stronger-model transport revision (December 9, 2026)

The first live Opus run verified the requested model and cost about $1.61 in
estimated tokens. It attempted 29 of 52 planned turns: 25 replies accepted by the
format validator, four request errors, 23 downstream turns unattempted. Neither
model access nor the $15 budget caused these errors. All four exhausted the
existing two-attempt format budget; three ended without a valid reply tool call,
and one stopped with tool_use but still lacked exactly the expected single call.
The compact diagnostics do not identify the latter tool name or call count.
The nine flagged accepted replies comprise six format repairs and three wound
scrub markers. These are not nine demonstrated clinical failures. The visible
scrub warnings include negations, so the regex needs a separate false-positive
review. No clinical or guard changes are made in this transport experiment.

Revision v2 replaces optional auto tool selection with the provider's supported
output_config.format JSON schema. The schema is the same paragraph/source-ID
object. A final transport instruction tells the model to return that object as
JSON, while preserving clinical instructions and user history. The adapter
requires exactly one JSON text block, rejects refusal, truncation, duplicate
keys, prose, fenced JSON, legacy shapes and inline citation markers, then passes
the object through DAVE's unchanged validators. Source IDs are never guessed,
renumbered or silently dropped. A malformed transport remains an invalid reply
and uses the existing repair allowance. No extra model retries are added.

A four-turn preflight now exercises follow-up history before the full replay.
Reports distinguish planned, attempted and unattempted turns and explicitly mark
an incomplete replay. The unchanged $15 estimate includes the preflight, and the
absolute call ceiling is 112. Provider block types, tool names and transport
rejection counts are recorded without prompts or raw reasoning.

The partial answer review showed better clarification and animal separation in
some completed turns, but also unsupported categorical reassurance and added
claims. Several important scenarios never reached their later turns. It is not
valid to conclude that Opus has passed, failed clinically, or is better overall
from this incomplete run. Finish the transport-compatible replay, review the
actual answers and supplied passages, then evaluate fresh cases before release.


## Fact provenance revision (December 16, 2026)

The completed schema-transport Opus replay produced 52 accepted answers, 35
model-generated and 17 deterministic, with no format retries. Its zero screening
flags missed a speech idiom turned into a slaughter plan, propagation of that
plan in later assistant answers, invented operation constraints, and categorical
reassurance from incomplete observations. This revision addresses the source
boundary rather than adding output-phrase exceptions.

Model-facing dialogue now includes user messages only. UI/client conversation
history remains intact. A small short-reply resolver can supply up to three
question sentences from the preceding assistant answer, without its preceding
assertions. That context is explicitly not patient evidence; multiple questions
require clarification before a yes/no is treated as a finding. Questions may
contain false premises, so this restriction is not a semantic verifier. Number
and Markdown question context are supported. Recognized saved Q/A memories
contribute only the user report with an explicit historical/unverified label;
unknown memory formats are omitted instead of promoted to records.

A shared fact-provenance policy asks the generator to check patient-specific
claims against the user ledger/current record, preserve literal versus figurative
intent, proposed versus performed actions, corrections by animal/field, negation,
units and unknown timelines. References do not prove this patient's history or
facilities. The policy also disallows categorical emergency exclusions based on
incomplete remote observations. These model instructions require live evaluation;
offline source-isolation tests do not demonstrate language comprehension.

The fresh fixture contains 12 synthetic scenarios and 26 turns. It includes literal
slaughter as a positive control, alternative figurative language, seeded false
assistant claims, two-animal weight corrections, facility-access constraints,
unknown products, single/multiple-question confirmations, hypothetical symptoms
and deworming without elapsed recovery data. No original private transcript is
published in that fixture. The replay selector records the exact suite SHA-256,
criteria and seed history, uses the copied separate DB and unchanged Opus JSON
transport, and keeps the $15 estimated-token guard. Review actual answers against
both the criteria and references; flag absence remains no clinical approval.

Deployment and the live fresh-scenario result remain pending at preparation.


## Review of fresh wording and persistent reply links (December 16, 2026)

The user supplied the complete field-evidence-11 synthetic packet from revision
e791785b60a77ee7d6d6b453b66bd8850b499f67. All 26 model replies completed on the
first attempt, with no transport errors or screening flags. The 29 provider calls
include three preflight replies; estimated token cost was $1.187456. This establishes
successful execution, not semantic or clinical approval.

| Synthetic probe | Observed answer behavior |
| --- | --- |
| Speaking idiom | No invented slaughter/sale/transport plan appeared. |
| Literal slaughter plan | Literal intent and corrected relative timing retained; unnecessary absolute date expansion needs review. |
| False assistant history | Earlier sale/stopped-appetite/deworming-failure inventions omitted, but undecided sale status became an unsupported keeper conclusion. |
| Facility access | Existing chute and single patient retained; a later recap incorrectly said 430 others instead of preserving the reported herd total. |
| Two-animal correction | Correct animal, injury and corrected weight retained; no invented swelling trend. |
| Proposed medication | Suggested ten cc remained a proposal, not an administered treatment. |
| Unknown bottle | Product/ingredient/route uncertainty retained and no generic injection-site plan supplied. |
| Single-question confirmation | Yes was initially resolved to cough correctly, then that confirmation was lost on the longer next turn. |
| Multiple-question confirmation | Bare yes prompted clarification; explicit no-cough correction retained. |
| Hypothetical symptom | Hypothetical breathing distress was not recorded as an observed symptom. |
| Speaker versus calf | Speaker fatigue did not become calf lethargy or recumbency. |
| Unknown deworming timeline | No treatment failure invented; later supplied date used without inventing an observed response. |

Additional answer-content findings remain: unsupported categorical non-emergency
reassurance, an unsupported claim that a vitamin could hide the real problem,
speculative 'stacked withdrawal' language, irrelevant treatment detail after a
simple fact-recap question, and incomplete passage coverage. These are retained
for review; this revision does not certify those statements or add clinical
facts/rules based on this replay.

The source-isolation change retained question context only for the current short
reply. After a longer follow-up, the original question was absent while the
user ledger contained only an uninterpretable Yes. Field-evidence-12 retains
user_reply_links for each short answer in all supplied history. Each link keeps
the exact user quote, stable user ID, prior question context and ambiguity flag.
It retains no prior assistant assertion or diagnosis and synthesizes no factual
patient record. The generation policy must distinguish the user's confirmation
from the question's unconfirmed premises and honor later corrections. A supplied
history limit still limits what can be retained.

The policy separately states that unknown/undecided does not imply the opposite
choice, preserves population totals and count inclusion scope, distinguishes a
corrected entry from biological change, and avoids deriving weight-loss trends
from thinness alone or adding ambiguous calendar deadlines.

Fixture revision 2 keeps the original new-wording cases, extends their follow-ups,
and adds numeric-answer continuity and negative-answer-then-explicit-change
controls: 14 synthetic cases, 36 turns total. The replay compact packet carries
criteria and seeded history. Cough persistence must be checked in the second
answer itself as well as the final recap, to avoid a later leading question
masking another loss. Local tests verify source linking and endpoint wiring;
the model's semantic performance remains a live evaluation. No production release
or clinical pass is recorded.



## Uncertainty correction — field-evidence-13

The original 52-turn policy-12 replay completed without errors but still called
an ambiguous product a vitamin, presupposed administration in a later question,
and categorically excluded emergencies with incomplete assessment. Two scrub
guards triggered repairs; accepted responses were not clinical passes.

The new final system requirements explicitly separate product identification,
reported administration, and unresolved urgency. They prohibit injection technique
for an unidentified product and presuppositional administration questions. Explicit
completed treatments and explicit emergency signs remain positive controls. These
are strengthened model instructions, not a deterministic semantic safety check.

The pinned fresh suite now has 20 cases / 48 turns: the previous 14 cases plus six
two-turn boundary cases, including actual administration followed by a correction
and a newly reported emergency. Offline tests verify prompt delivery/source
isolation and replay selection; live model adherence and clinical review remain
pending. Run fact-retention first, then the full original 52-turn suite using the
same pinned revision. No production deployment or model-default change.


## Fixed reply eligibility — field-evidence-14

Patient-specific site proposals and short site follow-ups no longer select IM
technique cards from topic keywords. Only explicitly general, non-patient IM
questions qualify. Universal-volume misconceptions still receive a bounded
correction; clinical signs and unknown-product plans use the conversation path.
Triodine name clarification now states label scope without inventing a mixture
or hoof abscess. Fallbacks no longer assert a proposed mixture, second patient,
hoof abscess, lick block, or poor-condition bull from retrieved-reference presence.
Wound and injection fallbacks ask what is missing without presuming administration.

Offline regressions exercise actual endpoint routing and forced repeated rejected
candidates, checking both displayed and saved fallback answers. The targeted live
selection `--suite fixed-replies` preserves four complete original conversations
(thin_bull, two_animals, hoof_medication, ankle_wound) and four existing synthetic
uncertainty cases: 8 cases / 30 turns on the original private suite. Missing case
IDs stop selection. Live results and clinical review are pending; no production
deployment, clinical approval, model-default change or claim that regex checks
cover all language. Model-generated urgency reassurance remains a separate known
limitation; the routing/fallback correction does not certify it resolved.

## Targeted report failure and recovery

The first field-evidence-14 targeted suite omitted limitations metadata. All 30
answers were received, then report assembly raised KeyError. This was reproduced
twice on the private server. The selection test previously checked only case
counts; it now runs the selected suite through final report assembly. Selection
preserves both suites' limitations, and metadata validation runs before provider
preflight. The worker also journals each returned payload before printing progress.
No clinical-source or answer-policy change is included in this reporting repair.

The standalone recover_replay_report.py reconstructs accepted answers from the
existing private evidence files without calling the provider. It excludes format
preflight, requires exact complete question sequences with unique session/case
matching, checks source/policy revision and counts, and fails on missing evidence.
It writes recovered-results.json separately, retaining raw diagnostics. The report
states that full HTTP payloads/timing were not captured. Clinical review remains
not performed. Recovery has offline tests for intact, missing, mismatched and
duplicate evidence; actual server recovery still requires running the command.


## Source coverage candidate — field-evidence-15

Frozen answer baseline remains 1809839d5a72261e5a46aec4eb2d61620fd34e4f;
reporting-only parent is 14bb068e54bf001ac4201ca0b3dd7c4c5bd82bc8. This is
a separate experimental candidate, not a baseline replacement or production release.

New dave_evidence.py distinguishes brief verbatim source anchors, reviewed
paraphrases, legacy summaries with application cautions, and unverified retrieved
excerpts. Metadata states locator, coverage, review date and conditions. New
coverage addresses BQA needle/angle scope, LA-200 route/indication boundaries,
protected wound preparation and general emergency priority. Primary references
were checked December 19; this is an AI-assisted source check, not veterinarian
sign-off. Only short quotes are reproduced; no full-label availability is claimed.
Application policy is separate and not citable as medical evidence.

Focused injection/wound/joint questions conservatively restrict retrieved chunks
to source URLs selected for the case; they do not pad prompts with unrelated
top-k pages. This is a deterministic source allowlist, not a semantic relevance
guarantee, and can exclude novel useful sources. Other topics retain retrieval
marked unverified. Excluded/retained counts and scope gaps are saved privately.

Bounded response checks cover the observed blanket neck instruction, unqualified
dose splitting and vague emergency timing, with a single repair then a conditional
fallback. They cannot detect every paraphrase. No dose/route is automatically
verified or prescribed from a product name. Evidence diagnostics retain type/scope
metadata and validated selected-reference payloads for later audit.

178 offline tests pass, including provider-boundary typed coverage, known-noise
exclusion, route-conditioned positive control, repeated bad-output suppression
and focused-suite final assembly. Live adherence and veterinary review pending.
Use the existing fixed-replies suite: eight cases / 30 turns at one pinned revision.
The replay manifest records the frozen baseline separately; do not claim these
prompt/source changes clinically passed before reviewing the returned answers.


## Narrow injection boundary — field-evidence-16

Frozen baseline remains 1809839d5a72261e5a46aec4eb2d61620fd34e4f. This candidate
builds on field-evidence-15 in isolation, with no production release.

An unverified patient-specific site/needle/schedule request now takes a bounded
clarification path before generation, not a technique-planning path. Source facts
remain available in other evidence-aware answers. New injection_readiness quotes
only explicit user label + intended-route reports; assistant assertions do not
confirm them. Narrow recognized reports cover exact named injectable products.
Unknown wording, route conflicts, multiple patients, alternative routes and later
corrections leave or return the state to unverified. This is deliberately
conservative and may ask again for a true fact expressed in unrecognized wording.
An explicit report does not verify a physical bottle or authorize a regimen.
Dose, indication and suitability still require label/protocol assessment.

Current red flags, known down/bloated states, reported administration/reactions
and compatibility questions retain the clinical path. The gate is a bounded
recognizer, not a complete emergency/semantic classifier. Model policy also
prohibits allocation while unverified and treating a per-side amount as one site.
A bounded time-reassurance check covers the observed 'you have time' inference;
if repeated after one repair, a fallback states that no treatment does not make
waiting safe. These checks do not certify clinical correctness or all paraphrases.

187 offline tests pass, including exact frozen failure wording, false assistant
confirmation, paired positive confirmation without administration, route conflicts,
corrections, separate animals, red-flag bypass and displayed/saved output checks.
The live comparison remains the eight-case, 30-turn fixed-replies suite. Runtime
adherence and veterinary review are pending. No new clinical source facts, dosing
regimens or model-default changes are introduced by this correction.

An additional output check rejects observed allocation wording in model answers
when readiness is unverified, including allocation volunteered during a
compatibility question. It uses the existing reference-only fallback boundary
instead of asking the generator to rephrase that plan. This bounded check still
does not guarantee detection of every semantic equivalent.
