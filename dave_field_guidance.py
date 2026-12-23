"""Checked field reference summaries and limited information replies.

Reviewed 2026-12-01. These summaries do not authorize an individual treatment,
replace a product label, or establish a diagnosis. Full references stay linked.
"""
import re

BQA = "https://www.bqa.org/Media/BQA/Docs/bqa-field-guide-2025.pdf"
GRAIN = "https://www.msdvetmanual.com/digestive-system/diseases-of-the-ruminant-forestomach/grain-overload-in-ruminants"
BLOAT = "https://www.msdvetmanual.com/digestive-system/diseases-of-the-ruminant-forestomach/bloat-in-ruminants"
LIMB = "https://www.msdvetmanual.com/musculoskeletal-system/lameness-in-cattle/upper-limb-lameness-in-cattle"
LA200 = "https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid=d14180ed-329c-464a-a9ac-b7bbf3d59536"
PLAIN_DRAXXIN = "https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid=258f413b-95e0-4082-a150-85af60b2af80"
TEMPERATURE = "https://www.msdvetmanual.com/multimedia/table/normal-rectal-temperature-ranges"
TRIODINE = "https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid=e64d9a18-dedc-4893-a449-d15dc88de17c"
ADULT_ENTERIC = "https://www.woah.org/en/disease/paratuberculosis/"
DEXAMETHASONE = "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=8dfbf5a4-bce7-4d53-847f-2317eefe2141"
WOUND = "https://open.lib.umn.edu/largeanimalsurgery/chapter/acute-wound-management/"
EXTRALABEL = "https://www.fda.gov/animal-veterinary/resources-you/ins-and-outs-extra-label-drug-use-animals-resource-veterinarians"

FACTS = {
    EXTRALABEL: "FDA permits certain extra-label uses under specified conditions, on a lawful veterinarian "
                "order within a valid veterinarian-client-patient relationship. Food-animal uses have "
                "additional diagnosis, identification, records and scientifically supported withdrawal "
                "requirements, and some extra-label uses are prohibited. General vet oversight or "
                "a product label alone does not establish that an individual proposed protocol meets "
                "those conditions. This assistant cannot certify its legality or authorize a regimen.",
    DEXAMETHASONE: "This reviewed bovine/equine dexamethasone injection label describes anti-inflammatory "
                   "and specific supportive uses, including primary bovine ketosis. It describes improved "
                   "appetite in that ketosis context, not a general appetite-suppression effect. This does "
                   "not diagnose ketosis or establish an appetite/weight-gain treatment for an emaciated bull. "
                   "Corticosteroids can mask infection signs; the cause and appropriateness need veterinary assessment. "
                   "Do not invent the rationale that dexamethasone typically suppresses appetite.",
    WOUND: "University of Minnesota large-animal surgical teaching separates superficial cleaning from "
           "assessment of deep structures, debridement and wound management. Hydrogen peroxide is harmful "
           "to wounds. Scrub is for surrounding skin/wound margins while the wound is protected; do not "
           "recommend detergent surgical scrub inside the wound. The wound surface can be cleaned with "
           "clean water or sterile saline. Surgical scrub detergents and concentrated antiseptics can damage tissue. Do not "
           "approve a peroxide/iodine/Scarlet oil/injectable-antibiotic mixture or choose its dilution from "
           "an unclear description. Wound depth, contamination and location determine veterinary management; "
           "an infected or wet wound does not automatically need to be left exposed to air. "
           "This teaching source is not an individualized cattle treatment or a drug label.",
    BQA: "BQA cattle guidance locates routine IM injections in the neck triangle ahead of the shoulder slope. "
         "The IM per-site maximum is 10 mL; a product may require a smaller volume. A verified total dose can "
         "require several sites; do not reduce the dose to fit equipment. Space sites at least 4 inches apart. "
         "SQ limits follow the product label or veterinarian. Product-specific routes take priority over general "
         "technique. BQA does not support routine dart treatment; device training, route, delivered dose and "
         "treatment records need veterinary consideration. The muscle of the shoulder or hip is not a routine alternative.",
    GRAIN: "Grain overload can cause diarrhea, depression, dehydration and collapse. The severity depends on "
           "feed type, adaptation, amount and animal factors. A normal or low temperature does not exclude "
           "serious grain-related disease. A history of grain feeding alone does not diagnose overload or "
           "prove a sudden increase. Clinical assessment determines management; do not invent a replacement "
           "grain ration or a multi-day safe waiting period for a thin, lethargic animal with diarrhea.",
    BLOAT: "High-grain diets can cause frothy feedlot bloat; bloat is not limited to lush legumes. Severe bloat "
           "can impair breathing and cause collapse and death. A down, bloated animal warrants immediate "
           "veterinary help. Different causes require different interventions; a lay description alone does "
           "not distinguish free-gas from frothy bloat. Do not improvise invasive treatment or force-feed a distressed animal.",
    LIMB: "Swelling around a cattle knee can involve skin, soft tissue or a joint. Septic arthritis often causes "
          "warmth, swelling, pain and marked lameness; examination and sometimes joint-fluid testing establish "
          "the diagnosis. Local warmth alone cannot locate the lesion or confirm joint infection. Normal "
          "walking does not establish that a persistent unexplained swelling is harmless. Duration does not "
          "establish whether swelling increased, decreased or remained the same.",
    LA200: "This reference is specifically Liquamycin LA-200 injectable (200 mg/mL oxytetracycline), not proof "
           "that an ambiguously named LA200/generic bottle is this brand. Its adult cattle IM/SC site limit "
           "is 10 mL; dose and interval vary with indication and route. The label lists several injection "
           "routes and notes BQA does not recommend IM administration. Verify the exact bottle, indication "
           "and animal class before calculating; do not transfer a regimen, interval or withdrawal to another formulation. "
           "Its cattle label includes specified bacterial pinkeye treated by systemic IM/SC injection. "
           "This is evidence that systemic antibiotics can treat pinkeye, not verification of dart delivery.",
    PLAIN_DRAXXIN: "Plain Draxxin injectable contains tulathromycin, not ketoprofen. Its label includes treatment "
                   "of Moraxella bovis pinkeye in eligible beef/non-lactating dairy cattle by systemic subcutaneous "
                   "neck injection. Do not transfer that indication to Draxxin KP or other formulations. "
                   "Systemic injection and a dart device are different issues: an effective drug does not establish "
                   "device suitability, delivered dose, route compliance or withdrawal for an individual protocol.",
    TEMPERATURE: "The MSD reference table lists adult beef cow rectal ranges of 98.0–102.4°F (36.7–39.1°C), "
                 "and dairy cow ranges of 100.4–102.8°F (38.0–39.3°C). A 101.1°F reading is within these normal "
                 "cattle reference ranges, not a mild fever. Check species/class, measurement and units; this "
                 "table does not diagnose illness or exclude serious disease when temperature is normal.",
    TRIODINE: "The reviewed manufacturer's Triodine-7 label describes superficial skin disinfection in listed "
              "species including cattle. It says not to use in body cavities or deep wounds. This label does "
              "not establish safety of a peroxide/Scarlet oil/injectable-antibiotic mixture, hoof surgery or "
              "opening an abscess. A similar product name does not verify the bottle or wound depth.",
    ADULT_ENTERIC: "WOAH describes a serious chronic intestinal disease in cattle that can cause diarrhea and "
                   "progressive weight loss despite normal appetite and body temperature. Clinical signs alone "
                   "are not diagnostic; laboratory confirmation is needed. This is background evidence that "
                   "normal appetite/temperature do not exclude serious enteric disease, NOT a diagnosis for "
                   "this animal. Do not presume deworming or grain explains unexplained wasting and diarrhea. "
                   "The veterinarian needs the duration, examination and appropriate tests.",
}


def field_references(context):
    topics = context["topics"]
    text = "\n".join(o["text"] for o in context["observations"])
    urls = []
    if topics["injection"]:
        urls.append(BQA)
    if topics["grain"] and topics["diarrhea"]:
        urls.append(GRAIN)
    if topics["diarrhea"] and topics["low_energy_or_thin"]:
        urls.append(ADULT_ENTERIC)
    if topics["bloat"] or topics["grain"]:
        urls.append(BLOAT)
    if topics["swelling"] and topics["joint_or_limb"]:
        urls.append(LIMB)
    if re.search(r"\bla\s*[- ]?200\b", text, re.I):
        urls.append(LA200)
    if topics.get("pinkeye"):
        urls.extend(url for url in (LA200, PLAIN_DRAXXIN) if url not in urls)
    if topics.get("pinkeye") or re.search(r"\b(?:off[ -]label|extra[ -]?label)\b", text, re.I):
        urls.append(EXTRALABEL)
    if topics["temperature"]:
        urls.append(TEMPERATURE)
    if re.search(r"\btriodine[ -]?7\b", text, re.I):
        urls.append(TRIODINE)
    if re.search(r"\b(?:dexamethasone|corticosteroid)\b", text, re.I):
        urls.append(DEXAMETHASONE)
    if topics.get("wound"):
        urls.append(WOUND)
    return [(FACTS[url], {"source": url, "review_date": "2026-12-01"}) for url in urls]


def _reply(text, urls, ids):
    if any(url not in ids for url in urls):
        raise ValueError("A checked field reply is missing its supplied source")
    source_ids = [ids[url] for url in urls]
    return {"answer": text + " " + " ".join(f"[{i}]" for i in source_ids), "source_ids": source_ids}


def field_information_reply(question, context, ids, *, image_present=False):
    """Answer limited technique questions; do not generate a treatment plan."""
    if image_present:
        return None
    topics = context["topics"]
    if (topics['swelling'] and topics['joint_or_limb']
            and re.search(r'\b(?:eating|appetite)\b',question,re.I)
            and re.search(r'\b(?:alone|only|by itself)\b',question,re.I)
            and re.search(r'\b(?:emergency|stable|stability|urgent)\b',question,re.I)):
        from dave_evidence import EMERGENCY
        return _reply(
            "Eating alone does not establish that the animal is stable or rule out an emergency. "
            "Urgency depends on the current signs; swelling around a joint also needs individual assessment. "
            "If there is severe breathing difficulty or inability to rise, contact your veterinarian immediately. "
            "What have you observed about breathing and the ability to stand?", [EMERGENCY,LIMB], ids)
    if (topics["bloat"] and re.search(r"\bblocks?\b", question, re.I)
            and re.search(r"\bhay\b", question, re.I)
            and not (context["reported_emergency"]["down"] is True and context["reported_emergency"]["bloat"] is True)
            and not re.search(r"\b(?:bloated|distress\w*|breath\w*|down|swoll\w*|diarrh\w*)\b", question, re.I)):
        return _reply(
            "Hay and a lick block don't tell me whether these cattle have bloat right now. "
            "Block colour doesn't identify its ingredients, and some hay can also cause bloat. "
            "Are any cattle showing left-sided swelling, breathing difficulty or inability to stand? "
            "Those signs need urgent veterinary help. If this is prevention planning, what does the block label say?",
            [BLOAT], ids)
    if (topics.get("wound") and re.search(r"\bperoxide\b", question, re.I)
            and re.search(r"\b(?:mix\w*|scarlet oil)\b", question, re.I)
            and not re.search(r"\b(?:dose|cc|ml|how much|how often|gave|injected|overdose)\b", question, re.I)):
        return _reply(
            "I can't approve that wound mixture. Hydrogen peroxide can damage wound tissue, "
            "and mixing Scarlet oil or an injectable antibiotic into it is not validated by the wound reference. "
            "I also can't confirm the depth or cause of a lesion from text. "
            "Is there already an opening or drainage? Severe pain, deep damage or swelling "
            "near a joint needs veterinary assessment today; don't open it yourself.", [WOUND], ids)
    if re.fullmatch(r"\s*(?:dave[, ]+)?triodine[ -]?7[.! ]*", question, re.I):
        return _reply(
            "Triodine-7 is a topical skin antiseptic. The reviewed manufacturer's label limits it to "
            "superficial wounds and says not to use it in deep wounds or body cavities. "
            "Those label facts do not establish whether it fits the problem you are asking about. "
            "What are you considering using it for?", [TRIODINE], ids)
    # Preserve the one known emergency while asking what the unclear object is.
    if (context["reported_emergency"]["bloat"] is True and context["reported_emergency"]["down"] is True
            and not context["reported_emergency"]["multiple_subjects_possible"]
            and re.search(r"\bcalving too\b", question, re.I)
            and re.search(r"\b(?:reach|tool|far|enough)\b", question, re.I)
            and not re.search(r"\b(?:cow|another animal|second animal)\b", question, re.I)):
        return _reply(
            "What equipment do you mean by ‘calving too’? I can't identify the tool from that wording. "
            "The bull you described as down and bloated still needs an emergency vet now. "
            "Tell the vet what equipment you have; don't force an unidentified tool into him or puncture the abdomen yourself.",
            [BLOAT], ids,
        )
    if not topics["injection"]:
        return None
    # New clinical signs, drug selection, drug combinations, timing, darting,
    # dose calculations and pictures require the clinical/model path.
    if re.search(r"\b(?:swoll\w*|swell\w*|bleed\w*|bloat\w*|diarrh\w*|"
                 r"fever|breath\w*|collapse\w*|died|reaction|how often|interval|"
                 r"repeat|penicillin|mix\w*|together|dart|dark gun|"
                 r"withdraw\w*|how many cc|how much|dose per|mg/kg|mg/lb|"
                 r"already|gave|injected|accident\w*|overdose|cannot|can't|sick|weak|"
                 r"transdermal|paste|horse|dog|goat|sheep|pig|human)\b", question, re.I):
        return None
    if re.search(r"\b(?:every animal|each animal|all (?:the )?(?:cattle|animals|cows))\b", question, re.I) and re.search(r"\b\d+\s*(?:cc|ml)\b", question, re.I):
        return _reply(
            "No—there isn't one fixed cc dose for every animal. The actual treatment dose depends on the "
            "exact product, concentration, weight, animal class, indication and route. BQA's 10 mL IM "
            "per-site limit is not a universal treatment dose. A dart's capacity doesn't set the dose either. "
            "Which exact product and animal are you asking about?", [BQA], ids)
    if not re.search(r"\b(?:neck|shoulder|hip|injection sites?|needle|good location)\b", question, re.I):
        return None
    # A topic marker locates references, not a verified route or product. Only
    # standalone, explicitly general IM questions qualify for technique cards.
    # Patient-specific plans, unknown bottles and short follow-ups go to the
    # evidence-aware model, even if their history mentions neck injections.
    general_im = (re.search(r"\b(?:general|generally|routine)\b", question, re.I)
                  and re.search(r"\b(?:IM|intramuscular)\b", question, re.I)
                  and not re.search(r"\b(?:he|she|him|her|his|this|that|my|our|bull|calf|steer|bottle|product|cc|ml)\b|\d", question, re.I))
    if not general_im:
        return None
    return _reply(
        "For routine cattle IM injections, BQA uses the neck triangle ahead of the shoulder slope. "
        "Properly separated sites on both sides of the neck can be used. The general IM limit is "
        "10 mL per site; follow any smaller product limit and space sites at least 4 inches apart. "
        "These general IM principles do not identify a product, establish its route or approve a total dose. "
        "Follow the exact product label and veterinary protocol before applying them to an animal.",
        [BQA], ids)


def reported_emergency_reply(context, ids):
    """Current explicit critical reports outrank product and fallback questions.

    Preserve each source quote rather than merging signs across patients. This
    escalation rule still needs cattle-veterinarian adjudication before release.
    """
    emergency = context['reported_emergency']
    critical = {key for key in ('breathing_distress', 'unable_to_rise') if emergency.get(key) is True}
    if critical:
        evidence = [e for e in emergency['evidence'] if any(e.get('reports', {}).get(key) is True for key in critical)]
        quote = evidence[-1]['quote'] if evidence else ''
        text = "Contact an emergency veterinarian now. "
        if quote:
            text += "You reported: \"" + quote + "\". "
        text += "Do not delay that call to work out an injection plan. Tell the vet the current signs and any treatment already given."
    elif emergency['down'] is True and emergency['bloat'] is True and not emergency['multiple_subjects_possible']:
        text = "The animal you reported down and bloated needs an emergency veterinarian now. Follow the vet's instructions rather than attempting an invasive intervention."
    else:
        return None
    from dave_evidence import EMERGENCY
    return _reply(text, [EMERGENCY], ids) if EMERGENCY in ids else {'answer':text, 'source_ids':[]}


def guarded_fallback(question, context, ids, *, issues=()):
    """Bounded reply after a repeated known-failure check, never a new diagnosis."""
    topics = context["topics"]
    urgent = reported_emergency_reply(context, ids)
    if urgent:
        return urgent
    if "unsupported_time_reassurance" in issues:
        return {"answer": "Not having given a treatment does not establish that waiting is safe. "
                "I cannot assess urgency without knowing the animal's current signs. "
                "Is the animal struggling to breathe, unable to rise or otherwise in distress? "
                "If so, contact your veterinarian immediately.", "source_ids": []}
    if "vague_emergency_timing" in issues:
        from dave_evidence import EMERGENCY
        return _reply(
            "I can't fully assess urgency remotely. If the animal is struggling to breathe or cannot rise, "
            "contact your veterinarian immediately rather than waiting for routine assessment. "
            "Which signs are actually present now?", [EMERGENCY], ids) if EMERGENCY in ids else {
                "answer": "I cannot substantiate that urgency advice. If there is severe breathing distress, contact an emergency vet now. Which signs are present?", "source_ids": []}
    if set(issues).intersection({"unscoped_route_instruction", "unconfirmed_injection_allocation"}):
        return _reply(
            "I can't confirm an injection plan from general site guidance. Which exact product and labeled route "
            "are you asking about? IM neck guidance does not establish how an IV-only product should be given. "
            "A proposed amount per side is not necessarily one injection site.", [BQA], ids) if BQA in ids else {
                "answer": "I cannot verify a product or route from this information. What exact product and label directions are you asking about?", "source_ids": []}
    if (context["reported_emergency"]["bloat"] is True and context["reported_emergency"]["down"] is True
            and not context["reported_emergency"]["multiple_subjects_possible"]):
        return _reply(
            "The animal reported down and bloated needs an emergency vet now. "
            "Follow the vet's instructions rather than trying an invasive intervention. "
            "Describe the animal's breathing and any equipment you are asking about.",
            [BLOAT], ids)
    if topics["grain"] and topics["diarrhea"]:
        return _reply(
            "The animal's condition and feeding history need veterinary assessment; a normal temperature "
            "doesn't establish that this is harmless adjustment. Contact your vet today about the symptoms "
            "and ration history. I can't diagnose the cause or give a replacement grain amount from this chat. "
            "If he becomes unable to stand or has breathing difficulty, get emergency help.", [GRAIN], ids)
    if topics["diarrhea"] and topics["low_energy_or_thin"]:
        return _reply(
            "Unexplained poor condition and diarrhea deserve veterinary assessment. Normal appetite, "
            "a normal temperature or previous deworming do not establish the cause or rule out serious "
            "intestinal disease. Contact your vet for triage today; don't wait for a fever before asking "
            "for help. How long has the diarrhea been present, and is the animal drinking normally?", [ADULT_ENTERIC], ids)
    if EXTRALABEL in ids and set(issues).intersection({"unverified_treatment_promise", "unverified_dart_plan_promise", "blanket_extralabel_authorization"}):
        text = (
            "I can explain the product's labeled uses and directions. A bottle label does not tell me "
            "what amount was actually given or establish whether this particular off-label use meets "
            "the applicable conditions. That requires the treating veterinarian's assessment, protocol "
            "and withdrawal decision. Reported improvement does not establish those decisions."
        )
        urls = [EXTRALABEL]
        if BQA in ids:
            text += " A labeled injection route also does not verify delivery by a dart device."
            urls.append(BQA)
        return _reply(text, urls, ids)
    if topics.get("pinkeye"):
        return _reply(
            "Some systemic injectable antibiotics have labeled pinkeye uses in eligible cattle—plain "
            "Draxxin and Liquamycin LA-200 are examples. That does not transfer the indication to Draxxin KP "
            "or establish a safe dart protocol. The product, animal class, route, delivered dose and withdrawal "
            "need to match the veterinarian's plan. Which exact bottle and animal are you discussing now?",
            [LA200, PLAIN_DRAXXIN], ids)
    if topics["bloat"]:
        return _reply(
            "I can't determine current bloat status from this information. Are any cattle showing "
            "left-sided swelling or breathing difficulty now? A distressed or down, bloated animal "
            "needs an emergency vet; feeding prevention advice is a separate question.", [BLOAT], ids)
    if TRIODINE in ids and re.search(r"\btriodine[ -]?7\b", question, re.I):
        return _reply(
            "The reviewed Triodine-7 label is for superficial skin wounds and excludes deep wounds and body "
            "cavities. A retrieved label does not establish which product you have or how it should be used here. "
            "What exact product and intended use are you asking about?",
            [TRIODINE], ids)
    if topics.get("wound"):
        return _reply(
            "I can't determine wound depth or choose a dressing or pain medicine from this description. "
            "A deep cut near a joint, "
            "marked pain or worsening signs needs veterinary assessment today. Don't put peroxide, "
            "concentrated scrub or homemade mixtures into an open wound. "
            "How deep does the wound appear, and is it draining?", [WOUND], ids)
    if DEXAMETHASONE in ids and re.search(r"\bdexamethasone\b", question, re.I):
        return _reply(
            "Dexamethasone is a corticosteroid. The reviewed cattle label does not support saying it "
            "typically suppresses appetite; it can mask signs of infection. That does not make it a "
            "weight-gain treatment. A reference does not identify the bottle or establish a reason to use it. "
            "What exact product and problem are you asking about?", [DEXAMETHASONE], ids)
    if topics["swelling"] and topics["joint_or_limb"]:
        return _reply(
            "I can't establish a diagnosis or a size trend from this description. Persistent unexplained limb "
            "swelling, particularly with warmth or discomfort, warrants a veterinary assessment. "
            "Duration alone doesn't tell us whether a swelling is getting bigger or smaller. "
            "What size change, if any, have you actually observed?", [LIMB], ids)
    if topics["injection"]:
        return _reply(
            "I can't establish a product, route or treatment plan from an injection topic alone. "
            "What exact product and label directions are you asking about? Has any been given? "
            "If so, report the amount, route and time to your vet. A suggested volume is not a verified dose.", [BQA], ids)
    return {"answer": "I couldn't substantiate that advice. What is the animal's main symptom right now? "
            "If it is down or struggling to breathe, contact an emergency vet now.", "source_ids": []}
