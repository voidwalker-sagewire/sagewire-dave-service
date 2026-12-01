# Injection guidance and observation tracking — field-evidence-4

Status: draft, production hold. New provider/model replay pending.

## Changes

- Reviewed BQA technique summaries distinguish the total dose from the volume
  at one site, describe routine cattle neck sites, and retain product-specific
  routes/limits. A general technique reply is not a prescribed dose or a dart
  protocol. Named injectable flunixin products do not inherit horse IM use.
- Limited, cited reference replies cover common location/needle questions;
  dose/interval questions, combinations, new clinical signs and images still
  use the clinical/model path. Missing images cannot approve a particular site.
- A user-only observation ledger retains complete supplied history independently
  of the bounded model chat window. It preserves source quotes, uncertainties,
  negation and correction evidence. Durations do not create size trends, and
  temperature/grain quantity do not become a diagnosis or replacement ration.
- Named/possibly multiple subjects stay in separate quotes. Derived emergency
  hints do not combine down/bloat reports across possibly different animals.
  Explicit later standing reports and denied/hypothetical bloat are retained.
  This is conservative pattern-based context, not a complete patient model.
- Known-failure checks cover selected unsupported trends, invented second
  animals, grain/deworming reassurance, improvised injection sites, incorrect
  dose-splitting, some unsupported treatment instructions and dart endorsements.
  A rejected candidate gets one model repair attempt. A repeated failure or
  unusable repair receives a bounded source-linked fallback. Rejected candidates
  are not returned or saved as conversation memory.
- The isolated replay retains full user history, reports model attempts and
  guard interventions, and pools supplied reference passages with exact per-turn
  IDs. A repaired/fallback reply still carries the review flag; it is not counted
  as a clinical pass. Product/reference-only replies do not claim a model run.
- The rerun launcher adds --follow, which streams the separate test's progress
  and prints the compressed complete report for chat. No phone download, public
  test-service port or Google credential is needed.

## Validation

88 local tests pass; Python compilation and diff whitespace checks pass.
Model, Sheets and vector dependencies are stubbed in endpoint tests.

An additional private check fed all 52 previously accepted replies back into the
new handler as fault inputs. Thirteen turns used checked information/reference
paths; nine persistent known failures used bounded fallbacks; thirty did not
trigger these checks. These counts are fault-injection observations, not live
model results, an improvement percentage, or medical certification. The private
case text and output are not committed to this repository.

## Limits and next acceptance step

The guards are language patterns, not a semantic or medical validator. They can
miss novel paraphrases and need human review of false positives. The label and
field summaries are intentionally limited; their original sources must be
reviewed when guidance changes. No individualized dose calculator, drug schedule,
protocol authorization, or invasive procedure is added. A cited source proves
provenance, not semantic support.

Keep this branch draft. Run the pinned code against the existing isolated test
DB/cases, then review every answer and cited passage. In particular check triage,
product identity/route, site limits, repeated-dose requests, response to pressure,
clinical unknowns, and whether the tone is useful rather than repetitive. No
negative screen or accepted HTTP response establishes clinical correctness.
Independent veterinary review remains required before clinical release.

The actual provider/model run cannot start from this workspace: it has no SSH
identity/agent or on-server model credential. The user can run the prepared
command through their existing Termux connection. This copies only the stopped
private replay and overlays pinned source into a new test directory/container;
production DAVE, animal records and production volumes remain untouched.
