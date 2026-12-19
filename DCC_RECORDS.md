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
