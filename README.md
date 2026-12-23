# DAVE — SageWire Vet AI Service

**DAVE** = *Don't Always Visit the Emergency vet.*
A cattle-health field assistant. Reads live animal records from a Google
Sheet, searches a veterinary knowledge base (180+ references), and answers
in plain language for working ranchers.

Built to the **SageWire Service Creation Playbook** standard.

---

## What DAVE is (and isn't)

- **A SERVICE.** Products (like the DAVE chat UI `vet.html`, or HerdMate)
  depend on DAVE. DAVE never depends on a product.
- DAVE **owns its vet knowledge** (vet docs + conversation memory) — that's
  Dave's brain, specific to being a vet.
- DAVE **reads** the operation's Google Sheet for animal records.
- DAVE **may call** the general-purpose RAG service (`RAG_SERVICE_URL`) for
  non-vet documents (manuals, SOPs, labels). Service→service is allowed.

---

## Service facts (Server Atlas)

```
SERVICE:  DAVE
DOMAIN:   https://dave.sagewire.dev
SERVER:   159.203.129.179
PORT:     5005
REPO:     voidwalker-sagewire/sagewire-dave-service
HEALTH:   https://dave.sagewire.dev/health
STATUS:   (set when deployed)
```

---

## Endpoints

- `GET  /health` — SageWire-standard health check.
- `GET  /vet/health` — legacy health (kept for the existing frontend).
- `GET  /vet/status` — knowledge-base + memory doc counts.
- `POST /vet/ask` — main endpoint. Ask a question about an animal.

### `/vet/ask` request (JSON)
```json
{
  "question": "what's going on with 765?",
  "tag_epc": "765",
  "herdmate_sheet_id": "1ziqvEJRYmqf4IvYLa4Ij3z4I-swln4nAMJI6gLlzlGI",
  "operation": "DCC",
  "pasture": "North",
  "weather": "hot",
  "image_base64": null,
  "image_type": "image/jpeg",
  "conversation_history": []
}
```

### Conversation and evidence behavior

Clients may send `session_id` (a fresh random ID for each new animal
conversation). Current-session messages are never returned as prior field
conversations. Memory is namespaced by user, operation, and sheet. Shared
default identities and clients without session IDs do not read or write
cross-session memory. These namespaces are caller-supplied, not authentication;
the existing API still needs an authenticated identity boundary before this
can be treated as multi-user isolation.

Previously stored `field_case` records remain on disk but are excluded from
recall: they contain unverified AI replies, not confirmed diagnoses/outcomes.
New records are `field_conversation`. No historical records are deleted.

Reference searches include user observations from the conversation, not just
the last short follow-up. The API forces the Haiku model to use a single
`submit_field_reply` tool with answer/source fields, rather than relying on a
prompt asking it to print JSON. The service reads the tool input, validates
passage IDs, renumbers inline citations, and returns
only the sources actually cited. Invalid citation output returns HTTP 502 and
is not saved to memory. Existing clients continue to receive an ordinary
`answer` string and `sources` list.

`confidence` is now `unverified`; retrieving a nearest-neighbor passage is not
a measurement of clinical confidence. `evidence_status` is `cited_references`
or `no_supporting_reference`. **Citation validation proves provenance, not
semantic support or clinical correctness.** Retrieval quality and adherence to
the revised triage/medication instructions require live-model evaluation and
veterinary review before clinical reliability claims.

Deploy `dave_conversation.py` alongside `herdmate_vet_api.py`. The Dockerfile
copies both. Deploy the updated Vet Station client to enable session-aware
memory there. Older clients retain normal chat but need a session-ID update
to participate in cross-session memory.

Validation: `python -m unittest discover -s tests -v` (44 offline tests; the
encryption checks require `cryptography` in the test environment).
These test orchestration and citation/memory rules with external dependencies
stubbed; they do not assess model medical advice or a live Chroma deployment.

### Replaying field cases before a field release

`tests/field_case_replay.py` accepts the original exported Markdown conversations
and saved MHT snapshot. It extracts exact user turns, old answers where present,
source-file hashes, and review criteria. Private exports and generated reports
belong outside this public repository; do not commit them or their photos.

```
python tests/field_case_replay.py prepare --input-dir /private/exports --output /private/suite.json
python tests/field_case_replay.py audit --suite /private/suite.json --output /private/baseline-audit.json
python tests/field_case_replay.py replay --suite /private/suite.json --api-base http://127.0.0.1:5006 --repeats 3 --output /private/revised-replay.json
```

Run the revised service separately on staging (for example PORT=5006), with
access to the intended veterinary corpus and model credential. Do not point it
at a writable production memory collection: use a separate Chroma data copy.
The replay uses no animal sheet or real user identity, which disables memory
read/write under the revised policy. It refuses known production URLs and
checks `conversation_policy_revision=field-evidence-16` before sending questions.

Each conversation starts fresh and uses the **newly generated** answers as its
history. Old AI answers are retained only for side-by-side review. Repeated runs
check for inconsistent behavior. Any failed turn stops that case so missing
context cannot silently distort later turns. Historic dates in filenames are
not evidence of the deployment's actual date or a diagnosis/outcome.

The supplied batch extracts to 8 conversations and 52 user turns; 47 recorded
answers are present. The bloat-photo export contains debug questions only,
so its 5 baseline answers are marked missing. Image bytes and contemporaneous
animal-sheet snapshots are not supplied by these text exports. Text-only runs
must ask for missing photos/labels rather than claim to have read them.

The baseline audit flags known failure signatures for review. An absence of
flags is **not a clinical pass**. Medication review criteria link to exact
manufacturer labels on DailyMed and the manufacturer site; other clinical
criteria still need veterinary review. Every new model answer must be assessed
for factual consistency, urgency, relevant evidence, and useful next actions.

### Existing Docker server launcher

The private server-test bundle adds `server_case_launcher.py` (packaged as
`start_test.py`), `export_vet_corpus.py`, `seed_vet_corpus.py`, and
`server_case_worker.py`. It includes the exact private suite and revised source;
private transcripts are not committed here.

The launcher inspects the selected production DAVE container and requires the
expected deployed revision. It reuses that exact installed image, reads only
the veterinary reference collection, exports its text/metadata/vectors, and
seeds a brand-new database in a new private directory. No production memory,
Google credentials, network configuration, or volume mounts are inherited.
Model access stays on the server: the launcher copies only the model credential
and model settings into a temporary mode-600 env file and unlinks that file
after container creation. Docker's normal root/admin access to container
environments still applies.

The separate test container has no published ports or proxy labels, uses the
default bridge for model API access, and is limited to one CPU and 2 GiB RAM.
It runs in the background and stops its test API after the replay finishes.
Output records full answers, sources, errors, model/revision details, source
hashes, and review criteria. A successful HTTP reply is never a clinical pass.
Normal model API usage applies (one format-check request plus up to 52 question
requests for one complete pass of this supplied suite; errors stop the affected
conversation). The current worker checks one real provider reply first and
stops before the full replay if that format check fails.

The launcher tests are offline. Docker/image compatibility, reference export,
and the live model replay still need to be exercised on the existing server.

`tests/start_case_test_from_drive.py` can fetch the exact private bundle on the
server using DAVE's existing service-account credential. Grant only that verified
account reader access to the exact Drive file first. The bootstrap checks the
credential's account email and the expected archive SHA-256 before extracting
or starting anything. No public sharing or phone storage access is needed.
The download uses the Drive API; its project must have that API enabled.

If the existing Google account is unavailable, an authenticated encrypted
transfer avoids changing production credentials. Only AES-256-GCM ciphertext
is placed in `test-transfer/server-cases.aesgcm.json`; the random 256-bit key
is held separately and must never be committed. The server bootstrap reads
`DAVE_TRANSFER_KEY` from its private environment, removes it before launching
subprocesses, and passes it by stdin into a disposable decryptor. That
container reuses only the installed image, with no production mounts or env.
If needed it installs a binary `cryptography` wheel in its disposable layer.
After authenticated decryption, the archive hash is checked before extraction.
The same isolated replay launcher then starts. No Google credential is read
by this transfer path. Keep the key private: publishing ciphertext is safe
only while its corresponding key remains private.

If a replay fails response validation, `tests/diagnose_server_reply.py` can
capture one new raw reply, its stop reason, and exact validation exception from
a stopped replay's separate DB/code. It refuses production container names and
unexpected mounts. The raw diagnostic stays in the private replay output folder;
the normal API exposes only a validation reason, never an unvalidated answer.
Replay HTTP failures now preserve the response body for subsequent diagnosis.

The first real probe showed ordinary text with `stop_reason=end_turn`, rejected
by prompt-only JSON parsing. The native forced-tool path fixes that boundary
for the observed Haiku 4.5 model. It does not accept free text as an uncited
medical answer. Reference-ID agreement and truncation checks remain in place.
See Anthropic's tool definition/choice documentation:
https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools

`tests/rerun_server_cases.py` takes a stopped replay container and a pinned
revision, makes new copies of its private code/cases and isolated DB, overlays
the revised public source, and starts a new background test. The previous
report is retained. Opt-in validation diagnostics go to the new private output
folder, and reports include accepted-reply counts separately from clinical
review. No live production deployment is performed by this rerun helper.

---

## How DAVE reads the sheet (v4 — dynamic)

DAVE does **not** hardcode column names. It searches the configured
per-animal tabs, matches the tag against any identifier-looking column, and
hands the AI the **entire matching row** (all columns, whatever they're named
today). Rename/add/move columns in the sheet — no code change needed.

Searchable tabs: `Ranch Tracker`, `Calf Tracker`, `Palpation Log`,
`ScrotalExamLog`, `WatchList`, `Bovine Beacon`, `Animals`.

Duplicate tags (reused across years) are ranked: primary animal records
(Ranch/Calf Tracker) beat event logs (Palpation/Scrotal), active beats
sold/inactive, newest beats oldest. Others are flagged so DAVE can ask which
animal the rancher means.

The LIN (Livestock Identification Number — the GS1 provenance anchor) is
surfaced whenever present.

---

## DAVE's brain is a PERSISTENT VOLUME

The vet-knowledge ChromaDB is **data, not code**. It must live on a mounted
volume so it survives redeploys and reboots.

**Coolify persistent storage:** mount a volume at `/data/herdmate_vet_db`.
Set `CHROMA_DB_PATH=/data/herdmate_vet_db`.

Build the knowledge base ONCE (then it persists):
```bash
# inside the container or on a box with the volume mounted:
python herdmate_vet_ingest.py --dir /path/to/vet_pdfs
# or a single source:
python herdmate_vet_ingest.py --pdf /path/to/MSD_manual.pdf
```

---

## Environment variables

| Var | Required | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | ✅ | Claude API key. Never hardcode. |
| `CREDENTIALS_FILE` | ✅ | Path to Google service-account JSON (mount at `/data/credentials.json`). |
| `CHROMA_DB_PATH` | ✅ (prod) | Persistent path to the vet-knowledge DB. |
| `CLAUDE_MODEL` | optional | Defaults to `claude-haiku-4-5-20251001`. |
| `RAG_SERVICE_URL` | optional | General RAG service for non-vet docs. |
| `PORT` | optional | Defaults to `5005`. |

The service account must be shared on the Google Sheet (read access), and —
for photo reading later — on the AppSheet image Drive folder.

---

## Deploy ritual (per playbook)

1. Repo ✅ (this)
2. Files ✅ (`herdmate_vet_api.py`, `herdmate_vet_ingest.py`, `requirements.txt`, `Dockerfile`, `README.md`)
3. DNS — Porkbun A record: `dave` → `159.203.129.179`
4. Coolify — Build Pack: Dockerfile, Port Exposes: 5005, Domain: `https://dave.sagewire.dev`, add persistent volume + env vars + credentials mount
5. Deploy
6. `curl -I https://dave.sagewire.dev/health` → `HTTP/2 200`
7. Main endpoint test (`/vet/ask`)
8. Add to Server Atlas


For a readable private review transfer, the isolated replay launcher supports
`--follow --report-format json`. The compact report includes screening flags
alongside the actual answers and their origins. The default compressed transfer
is still available. A reply marked `guarded_reference` after a treatment-decision
boundary is a reviewed reference response, not model approval or a clinical pass.


Fact-provenance revision (`field-evidence-12`) sends user reports rather than
previous assistant assertions to the generator. Short confirmations receive
bounded prior-question context, explicitly not verified findings. Recognized
saved Q/A memories contribute their user report only. Unknown memory formats
are omitted. Current records, references and the user ledger retain their
separate roles. This source isolation is not a semantic or clinical guarantee.

For fresh synthetic scenarios, add `--suite fact-retention` to the pinned
isolated replay launcher (with `--model claude-opus-5-5` for the tested provider
transport). This selects 20 cases/48 turns, including intentional assistant-history
contamination, literal/figurative wording, corrections across animals, ambiguous
confirmations and proposed versus performed actions. The report carries review
criteria and explicit seed history for manual answer assessment. No automated
clinical passes are assigned. The standard `--suite previous` keeps the copied
private cases. Each replay still uses a separate DB, a preflight and the existing
$15 estimated-token budget for Opus.


In `field-evidence-12`, the user ledger also keeps `user_reply_links`: exact short
user answers associated with their preceding question sentences throughout the
supplied history. This preserves an earlier yes/no or numeric response after a
longer later message. A question alone is not a patient finding, multiple-question
confirmations remain ambiguous, and later user corrections take precedence. This
is dialogue evidence, not a model-written record of inferred patient facts. It
cannot recover history that the client did not supply.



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


## Release readiness — field-evidence-17

The current status, verified checks and remaining release gates are in
[docs/DAVE-Release-Review.md](docs/DAVE-Release-Review.md).
This candidate includes the current read-only DCC records integration and
UHF-first plain history summaries; see [DCC_RECORDS.md](DCC_RECORDS.md).
The frozen answer baseline remains unchanged. Clinical review has not been performed.
