# Injection guidance and observation tracking — field-evidence-5

Status: draft, production hold. The new live-provider replay is pending.

## Evidence from the prior candidate

The December 1 isolated field-evidence-4 replay produced 51 accepted replies and
one citation-contract error across eight cases / 52 turns. All seven reported
source hashes matched the tested commit. Reviewing the actual replies found
clinical and conversational failures despite zero automatic flags. These include
normal temperature called fever, false blanket claims about systemic pinkeye
antibiotics, unsupported ration/wound instructions, repetitive site guidance and
a universal-dose question answered as needle technique. Acceptance was not a
clinical pass. Private transcripts and supplied passages remain outside git.

## Changes in this candidate

- Preserve the user-only quoted observation ledger, separate animal uncertainties,
  explicit changes and unknowns; never infer swelling trend from duration.
- Distinguish universal dose, per-site volume, anatomical location and needle
  technique. Answer front-shoulder and large per-side proposals specifically.
  Product-specific routes take priority; no individual dose calculator is added.
- Add reviewed temperature, plain Draxxin, Liquamycin LA-200 and Triodine-7 facts.
  Systemic antibiotic efficacy is distinct from a dart device or KP indication.
  Background enteric-disease evidence prevents normal appetite/temperature or
  deworming becoming an all-clear; it does not diagnose the animal.
- Extend narrow failure patterns for false fever, unknown fever, systemic pinkeye
  myths, route/device confusion, unverified ration or topical-mixture approval,
  and positive instructions to remove dead tissue without veterinary assessment.
- Give invalid model output one format-repair attempt without relaxing citation
  validation. Format and clinical repairs share a two-call maximum. Repeated
  clinical failures use bounded cited fallbacks; repeated format failures remain
  errors. Refusals are not retried as a format repair.
- Include model-attempt counts in structured errors and replay totals. Provider
  calls are not equivalent to billable usage metrics. The preflight is separate.

## Validation and limits

98 local tests pass, including endpoint fault injection for citation mismatches,
the shared repair budget, revised routing and observed response failures.
Endpoint model/Sheets/vector dependencies are stubbed. Compilation passes.
These are software checks, not new live-model results or medical certification.

The guards are language patterns, not a semantic medical validator. Citations
prove provenance, not support for every claim. Independent veterinary review of
triage, wound care and drug guidance remains necessary before clinical release.
Keep the branch draft; replay the same private cases on the pinned candidate and
review the actual replies and supplied passages again. Production is unchanged.
