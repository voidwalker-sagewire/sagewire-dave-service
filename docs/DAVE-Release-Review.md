# DAVE release candidate — engineering review

Status: HOLD for live-provider evaluation and cattle-veterinarian review.
Clinical passes: zero. Production was not changed by this review.

The preserved answer baseline is `1809839d5a72261e5a46aec4eb2d61620fd34e4f`
(field-evidence-14). Work began from clinical branch
`3920839e1b67bc06c1f8ed4623ff57fc2bafe4ce` (field-evidence-16).
The candidate is field-evidence-17 and incorporates the current DCC records
source from `71b2c59b9fc2ce3af3eaa60c0b47b3e6a63f543c`.
The frozen directory was tested without changes; its hashes are recorded in
`release-evidence.json`. This is a source/test comparison, not clinical approval.

## Completed engineering work

- Patient injection planning stays behind product/route clarification. Even an
  explicit product-and-route report does not authorize a dose or repeat regimen.
  A proposed amount per side is not presumed to be one injection site.
- Current explicit critical reports take priority over product cards and generic
  fallbacks. A known inability to rise or severe breathing report is not converted
  back into an unanswered question. Negations, hypotheticals and statements
  quoting an earlier assistant do not establish a critical sign.
- Authenticated records ambiguity does not postpone an emergency-contact reply.
  No animal history is selected or blended when the identity remains ambiguous.
- The narrow question about eating alone establishing stability gets a bounded
  uncertainty answer. It does not turn unchecked observations into normal signs.
- Checked source excerpts, summaries and application policy remain distinct.
  Focused source selection excludes unrelated pages; an invented citation ID is
  rejected and the rejected answer is not saved as a field memory.
- Current DCC UHF-first lookup, read-only Google authorization, LIN joins, ordinary
  history wording, grouped withdrawal gaps and no-model record summaries are
  retained. Private records and replies do not enter legacy shared field memory.

Two uncovered defects were fixed during this review: known emergencies could be
lost behind a generic fallback, and the clinical branch could have replaced the
newer DCC records integration. Product/route confirmation also still allowed a
regimen question to return to unrestricted generation; it now requests the actual
veterinary regimen instead of authorizing one from those two facts.

## What the tests mean

| Check | Result | Scope |
|---|---|---|
| Frozen baseline suite | 167 tests pass | Existing software contracts only |
| Clinical branch before this work | 187 tests pass | Existing software contracts only |
| Combined candidate suite | 294 run; 290 pass; 4 archived-payload checks skip | Records, HTTP, provenance, route and escalation plumbing |
| Fixed bad-answer probes | Frozen code blocks 1/11; candidate blocks 11/11 | Identical controlled provider stubs; NOT model accuracy |
| New real-provider calls here | 0 | No provider credentials are available in this workspace |
| Veterinary approval | Not performed | No clinical pass awarded |

The fault-injection suite and harness are `tests/release_failure_cases.json` and
`tests/release_failure_replay.py`. They intentionally supply known bad reply
patterns. Blocking them shows that those patterns are contained; it does not
prove the model will never produce another unsafe paraphrase. The recorded
answers in `release-evidence.json` are harness outputs, not newly generated
provider answers or patient findings.

## Source coverage recheck

Current primary pages were checked for these limited points. No patient regimen
was validated. The runtime still must be reviewed paragraph by paragraph after a
live replay; a valid supplied-source ID does not prove that its passage supports
the paragraph.

| Source | Verified coverage | Limit |
|---|---|---|
| [BQA field guide](https://www.bqa.org/Media/BQA/Docs/bqa-field-guide-2025.pdf), printed pp. 32–34 | Distinguishes routes, includes IM needle/angle guidance and product-dependent technique | General guidance does not verify a bottle, an IV plan or an individual regimen |
| [Liquamycin LA-200 label](https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid=d14180ed-329c-464a-a9ac-b7bbf3d59536), cattle indications/dosage | Lists multiple cattle routes, specified infections and an IM/SC adult site restriction | An abscess description does not establish a listed diagnosis or a regimen |
| [Banamine injectable label](https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid=2e531abd-b3ec-4819-81a3-f51e6867658c), cattle warnings/precautions | Cattle IV route and breeding-bull restriction | Does not cover every formulation, combination or off-label decision |
| [Merck emergency medicine](https://www.merckvetmanual.com/emergency-medicine-and-critical-care/emergency-medicine-introduction/emergency-medicine-in-animals?media=full), primary survey | Life-threatening airway, breathing and circulation problems receive priority | General principle, not a cattle-specific remote triage score |
| [University of Minnesota wound evaluation](https://open.lib.umn.edu/largeanimalsurgery/chapter/acute-wound-management/), wound cleaning | Protect exposed wound during surrounding-skin preparation; distinguish the wound bed | Teaching includes hands-on surgical procedures that must not become lay instructions |
| [MSD upper-limb lameness](https://www.msdvetmanual.com/musculoskeletal-system/lameness-in-cattle/upper-limb-lameness-in-cattle), septic arthritis | Examination/testing and overlapping causes of swelling | Does not establish a diagnosis or an exact remote visit deadline |

## Live replay prepared, not completed here

The isolated server replay reconstructs the eight-case, thirty-turn selection
from saved original transcripts plus versioned synthetic fact-retention cases.
Its suite hash is recorded. It is not claimed byte-for-byte identical to the
old saved suite; the reconstruction and missing photos/labels are limitations.

The source and requested model/profile are pinned. The replay uses the existing
Opus profile and a $15 estimated-token cap with no model fallback. It copies only
the veterinary reference collection into a separate test database. It mounts no
production records credentials, publishes no ports and changes no live source,
configuration or database. A host-side receipt prevents an accidental rerun from
starting a second paid replay. Exact supplied passages, rejected candidates and
returned answers are retained in the private server output.

A fresh replay is necessary to see natural provider behavior. The 30 replies then
need human source/clinical review, not automatic approval based on low flag counts.

## Release gates still open

1. Complete the isolated provider replay and inspect every returned paragraph.
2. Obtain the cattle-veterinarian decisions in [DAVE-Cattle-Vet-Review.md](DAVE-Cattle-Vet-Review.md).
3. Test actual injury/label images, uncertain labels, multi-animal corrections and
   changing emergency signs; the existing replay is text only.
4. Confirm the exact candidate under the signed-in mobile workflow and current
   production dependency/image versions before any deployment.
5. Resolve all findings, pin that final source/model/reference configuration and
   authorize a separate canary deployment. This draft does not deploy itself.
