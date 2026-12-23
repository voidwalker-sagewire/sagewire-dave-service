# Standalone Dave: current DCC 2.1 records

Integration branch based on production main 6304a6467801b0b4e2501277849c2160773b0984.
Frozen clinical answer baseline 1809839d5a72261e5a46aec4eb2d61620fd34e4f and experimental clinical PR #2 remain unchanged. No model change or paid replay is part of this integration.

## Verified data contract

Read current DCC 2.1's `Ranch Tracker LIN` register. Join `Animal Weights LIN.LIN`, `Medical Treatments.Animal` and `Medical Cases.Animal` to its permanent `LIN`. Filter FarmID=DCC. Do not append Group Work records again: they already materialize into normal histories. Preserve dates, units, routes, review status, correction references and exclusions. No derived withdrawal clearance or new dosing plans.

The present register reuses ear tags across animals. Return a choice before loading a patient's histories; do not rank an animal into a diagnosis. Exact LIN/UHF or a unique UHF suffix can resolve directly. A newly named animal overrides the previous selection and discards its conversation context.

## Authorization and source configuration

Set `DCC_RECORDS_SHEET_ID` on the actual production API, or store versioned configuration at `/data/dcc_records_connection.json` on its existing persistent volume. Configuration is `{"schema_version":1,"enabled":true,"sheet_id":"<verified-current-source>"}`. The environment setting takes priority; conflicting existing settings must be reviewed. Do not use the legacy Scanner DCC sheet ID. Both older service-account lookup routes are blocked from reading the configured private source, including a cached row. No new workbook sharing or service-account access is needed.

This integration uses the signed-in caller's Google access token from the existing Scanner device-session refresh service. It verifies Google identity, then performs GET-only Sheets batch reads with that SAME token. Google enforces workbook permissions. The service account is never a fallback for DCC 2.1. Client email, operation name and browser-local sheet ID cannot authorize or change this connection. No DCC patient answers are read from or saved into the old client-email-keyed field-memory collection. No patient cache. Private responses use no-store.

Anonymous/public Vet Station remains separate. The new `web/dcc-vet.html` and `web/dcc-records.js` belong on **scanner.herdmate.ag**, using its existing authenticated origin. Do not copy the private DCC connection to davesvetstation.com. Existing sign-in remains at the Scanner; a saved private session automatically checks real record access. An explicit disconnect persists. Google account changes clear selected-animal data. Merely loading 155 reference documents does not show records are connected. The signed-in account needs Google read access to the source workbook; AppSheet app access alone is not direct Google Sheets permission.

## Verification

`python -m unittest discover -s tests -p 'test_dcc_records.py' -v`

`node --test tests/dcc_records_runtime.test.cjs`

Tests cover Google denial, expired/missing identity, required-table failure, ambiguous tags, LIN isolation, void/corrected records, group deduplication, missing/limited history, API prompt attachment, no model call for ambiguity, no private memory persistence, selected animal, stale local configuration, disconnect, and account change during a request. No clinical correctness claim.

Live Drive inspection was used to ground the table contract and validate a known animal's weight/treatment counts. Do not check private animal rows, source workbook ID, or OAuth credentials into this public repository. Tests use synthetic rows.

## Deployment boundary

Read-only `tests/inspect_records_deployment.py` identifies the actual Docker or systemd service serving the API and the Scanner page, including code hashes and mount destinations, without printing environment values. Obtain its output before selecting a deployment method. Do not replace an unrecognized live source file, mutate replay containers, change reference databases, or merge the experimental clinical branch to install this feature.

The Dec 19 host inspection matched the production API source to main 6304a64 and the standalone page to the reviewed old page on both hosts. `tests/apply_dcc_records.py` installs the pinned, checksum-verified payload into those labeled containers, writes only source configuration to the existing `/data` volume, and saves private host-side backups/receipts. It leaves all systemd copies alone. It compiles the API files, restarts only the labeled API container, verifies reference counts and anonymous denial, then installs the web assets. Piper also checks public asset hashes. A failed stage restores that host's previous files and restarts the old API when needed. A rerun with identical code/config is a no-op. Concurrent unrelated deployments cause a stop rather than overwrite. Retain the matching Git changes in the API and Scanner deployment repositories before later Coolify rebuilds; updating a running container alone is not deployment-source persistence.

After deploying API + both web assets and configuring the verified source, confirm anonymous `/vet/records/status` returns 401, public reference status remains healthy, and the signed-in page reports DCC 2.1. Test an ambiguous tag, choose the spring-born animal, verify dates/counts, and check a second animal with no history. A positive records status is required before calling it live. Retain previous image/code/config for rollback. Git publication and offline tests alone are not production activation.

## Ordinary treatment history (2026-12-21)

DCC's existing records remain normal treatment history. Optional amounts, routes,
administering-person details, lot numbers and source notes can remain blank.
Routine Dave history answers list the saved entries without blanket unconfirmed
or review language. The renderer groups only specific missing withdrawal inputs.
Saved withdrawal dates are displayed without requiring lot numbers or reviewer
approval. No date is guessed from a product name, and the history renderer never
announces current slaughter clearance.

The corresponding AppSheet change is recorded in `appsheet/withdrawal_rules.json`.
It was saved in place as version 1.000364, with 1.000363 as the prior restore point.
No tables, navigation, group materialization, treatment facts, weights or correction
history were rearranged. Active holds take priority before every clear outcome;
voids and superseded treatments remain excluded. A configured preset can calculate
its existing full-final-day end date only with an active, exact product, route and
species match; manual end dates remain available. No lot, reviewer name or source
certificate is a prerequisite. Existing broad status values are retained in stored
data but are hidden from ordinary forms and ignored by the new virtual summaries.

Validation: the AppSheet expression test evaluated 374 saved treatment rows,
including all six entries for the selected 149 heifer. The six entries showed
`Withdrawal period not set`, and superseded-correction handling remained intact.
Backend tests exercise blank optional fields, existing end dates, a missing product
or treatment date, zero-day periods, grouped missing inputs and the no-model records
path. No paid replay or patient-data edits are part of this change.

`tests/apply_ordinary_history.py` installs only `dave_dcc_records.py` on the active
Dave host. It verifies immutable downloads and known live controller/module hashes,
backs up the previous module, checks a synthetic renderer example without a model
call, preserves the reference count and anonymous 401, and rolls back on failure.
The frozen clinical baseline and the separate clinical replay branch are untouched.

## UHF-first animal lookup (2026-12-22)

Ordinary short animal numbers resolve against the UHF last four digits first.
Numeric input shorter than four digits is left-padded with zeros (`149` means
`0149`). Exact full UHF, LIN and LF identifiers remain supported. Only when
there is no UHF match does the resolver fall back to the exact handwritten or
printed EarTag. An explicit `ear tag`, `printed tag` or `handwritten tag` request
can use that secondary identifier directly. Existing five/six-character UHF
aliases are retained; short input never matches an arbitrary three-digit tail.

The first matching identity tier wins. A prior selection cannot override a new,
unique UHF match by sharing its ear tag. Multiple matches within a tier still
require selection; a deliberate choice is retained for that tier and subsequent
follow-up questions. No animal data, tag values or LIN history joins are changed.
The UI puts the four-digit UHF identity first, with the separate ear tag beside
it. Choices retain full UHF, type and birth/origin details. This also exposes
source records that share a full UHF without silently choosing or merging them.

Tests cover suffix/ear collisions, omitted leading zeros, duplicate full UHF and
suffixes, stale selection, exact identifiers, no-model history responses, and
LIN-only history joins. Mobile browser checks retain one document scroll and
verify the UHF-first selected-animal display. The clinical baseline is unchanged.

## Plain record answers for short lookups (2026-12-23)

Entering an animal number alone (for example `0353`) now uses the same direct
records renderer as a full treatment/weight history question. Simple animal
lookup and past-treatment questions also use that path. Previously these short
requests reached the general model, which could repeat legacy `Needs review`
values, endorse a processing protocol or attach unrelated veterinary references.

A record-only answer starts with UHF last four, then the separate ear tag and
animal type. It lists the saved weights and treatments, including dates, amounts
and routes when present, plus recorded withdrawal dates or grouped specific
missing withdrawal inputs. It does not infer age, protocol completeness, treatment
quality, label compliance or current clearance. Sources and similar cases are
empty, with no model, knowledge search or field-memory call. Old conversation
commentary cannot override the saved entries or be repeated by the renderer.

Questions containing new signs, treatment decisions, clearance requests or photos
stay on the existing clinical path. The clinical prompt, model configuration,
reference collection, frozen clinical baseline, authentication, animal identity
priority, LIN joins, group deduplication and mobile page are unchanged. No patient
values or legacy stored status values are rewritten.
