"""Typed source coverage for focused reference review; no patient-state inference."""
import json
from dave_field_guidance import BQA, LA200, WOUND, LIMB

REVIEW_DATE = '2026-12-23'
EMERGENCY = 'https://www.merckvetmanual.com/emergency-medicine-and-critical-care/emergency-medicine-introduction/emergency-medicine-in-animals?media=full'

# Short verbatim anchors plus separately identified paraphrases. These are not
# full labels, individual protocols, or veterinarian-approved patient advice.
COVERAGE = {
    BQA: ('printed pp. 32–34', ['IM technique', 'needle selection', 'route scope'],
          'Cattle IM guidance; product directions override general equipment guidance.',
          'IM injections require at least a 3/4” needle to get into the muscle.',
          'The guide describes IM entry perpendicular to muscle (90 degrees). Needle selection also depends on skin thickness, size, viscosity and route; a minimum is not a universal suitable length. Neck-muscle guidance and IM volume limits do not describe IV administration.'),
    LA200: ('Cattle dosage; indications; administration', ['product routes', 'indication scope'],
            'Liquamycin LA-200, 200 mg/mL; verify exact bottle and indication; no individual regimen established.',
            'Liquamycin LA-200 is to be administered by intramuscular, subcutaneous, or intravenous injection.',
            'The cattle label lists foot rot and certain wound infections as well as other conditions. A user-described abscess does not establish one of these diagnoses. The adult cattle 10 mL site restriction concerns IM/SC, not an instruction to split an IV dose. The label discourages cattle IM use under BQA guidance.'),
    WOUND: ('Wound cleaning', ['wound protection'],
            'Large-animal teaching; not an individualized cattle prescription.',
            'The wound can be covered with sterile lube or gauze to protect it',
            'Surrounding-skin preparation is distinct from cleaning the exposed wound bed. Keep the wound protected during surrounding-skin scrub preparation; do not transfer detergent scrub instructions into the wound bed.'),
    EMERGENCY: ('Emergency Medicine in Animals; primary survey', ['breathing emergency', 'triage priority'],
                'General veterinary emergency principle, not a cattle diagnostic score.',
                'As life-threatening airway, breathing, and circulation problems are identified, immediate treatment is initiated',
                'Severe breathing compromise requires immediate veterinary contact before a routine knee workup. This does not establish that an unassessed calf has respiratory distress or that a quiet/eating calf is stable.'),
}

APPLICATION_RULES = '''
SOURCE APPLICATION RULES (assistant policy; not quoted medical evidence):
Keep verbatim anchors, reviewed summaries/application cautions, and unverified
retrieved excerpts distinct. Do not say the linked full document lacks a topic
merely because the supplied excerpt is incomplete. Explicit coverage gaps require
clarification, not invented details or borrowing a regimen from another bottle.
Every actionable route/site/volume instruction must retain its product, animal
class and route condition in that sentence or paragraph. A disclaimer elsewhere
is insufficient. General IM advice cannot authorize an IV-only product as IM.
If the bottle or route is not verified, explain the conditional label fact and
ask for verification; do not command splitting this animal's dose into neck sites.
An allocation per side is not necessarily one injection per site. Clarify it.
Do not infer that a user-described abscess is foot rot or automatically extra-label.
State the diagnostic gap and keep veterinary/legal decisions separate.
Keep severe breathing distress distinct from routine 'call today' advice; give
immediate veterinary contact as the conditional next step for severe distress.
An unassessed animal's urgency remains unknown, not an automatic all-clear.
Protect the wound during surrounding-skin preparation. A citation may support one
fact without supporting every recommendation in the paragraph. Select only
sources that support the actual part; do not cite assistant policy as a source.
'''


def coverage_references(context):
    topics = context['topics']
    urls = []
    if topics['injection']:
        urls.append(BQA)
    if any('la200' in o['text'].lower().replace('-', '').replace(' ', '') for o in context['observations']):
        urls.append(LA200)
    if topics['wound']:
        urls.append(WOUND)
    emergency = context['reported_emergency']
    if (topics['injection'] or topics['wound'] or (topics['swelling'] and topics['joint_or_limb'])
            or any(emergency.get(key) is True for key in ('breathing_distress', 'unable_to_rise'))
            or (emergency['down'] is True and emergency['bloat'] is True)):
        urls.append(EMERGENCY)
    rows = []
    for url in urls:
        locator, covers, conditions, quote, summary = COVERAGE[url]
        common = dict(source=url, reviewed_on=REVIEW_DATE, locator=locator,
                      coverage=covers, conditions=conditions)
        rows.append((quote, dict(common, representation='verbatim_excerpt')))
        rows.append((summary, dict(common, representation='reviewed_summary')))
    return rows


def select_evidence(context, checked, retrieved):
    """Conservative source allowlist for audited topics, not a semantic ranker.

    Do not pad focused queries with top-k unrelated pages. Outside focused topics,
    retain retrieval, explicitly marked unverified. Excluded counts are recorded.
    """
    focused = (context['topics']['injection'] or context['topics']['wound'] or
               (context['topics']['swelling'] and context['topics']['joint_or_limb']))
    reviewed = []
    for doc, meta in checked:
        meta = dict(meta or {})
        meta.setdefault('representation', 'reviewed_summary_with_application_cautions')
        reviewed.append((doc, meta))
    for row in coverage_references(context):
        if row not in reviewed:
            reviewed.append(row)
    allowed = {m['source'] for _, m in reviewed if 'source' in m}
    kept, excluded = [], 0
    for doc, meta in retrieved:
        meta = dict(meta or {})
        if focused and meta.get('source') not in allowed:
            excluded += 1
            continue
        meta['representation'] = 'retrieved_excerpt_unverified'
        kept.append((doc, meta))
    return reviewed + kept, {'focused_source_allowlist': bool(focused),
                             'excluded_retrieved_chunks': excluded,
                             'kept_retrieved_chunks': len(kept),
                             'coverage_gaps': ['No patient-specific dose, compatibility or route verification supplied.']}


def reference_header(meta):
    return json.dumps({key: meta.get(key) for key in
                       ('representation', 'reviewed_on', 'locator', 'coverage', 'conditions')}, ensure_ascii=False)
