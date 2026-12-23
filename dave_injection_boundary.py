"""Conservative user-evidence boundary; never authorizes a treatment regimen."""
import re

PRODUCTS = {
    'Liquamycin LA-200 200 mg/mL': (r'\bliquamycin\s+la[ -]?200\b.*?\b200\s*mg\s*/\s*ml\b', {'IM','SC','IV'}),
    'Banamine injectable': (r'\bbanamine\s+injectable\b', {'IV'}),
    'Vetameg injectable': (r'\bvetameg\s+injectable\b', {'IV'}),
}


def injection_readiness(context):
    """Retain only explicit label + intended route reports for one animal.

    This narrow recognizer intentionally leaves other wording unverified. A
    recognized report is not bottle verification, prescribing or administration.
    Never infer confirmation from an assistant reply or listed possible routes.
    """
    unknown = {'status':'unverified', 'product':None, 'route':None, 'evidence':None}
    if context['reported_emergency']['multiple_subjects_possible']:
        return dict(unknown, reason='Multiple animal identities need explicit scoping.')
    state = unknown
    for observation in context['observations']:
        text = observation['text'].replace('’', "'")
        if re.search(r'\b(?:route|IM|SC|SQ|IV|product|bottle|banamine|vetameg|la[ -]?200)\b',text,re.I):
            state = unknown
        if re.search(r"\b(?:not confirmed|unidentified|unknown|can't read|cannot read|not sure|do not know|don't know|different bottle|route changed|correction)\b",text,re.I):
            state = unknown
        if (not re.search(r'\blabel (?:confirms|reads|says)\b',text,re.I)
                or not re.search(r'\b(?:vet prescribed|vet directed|intended route is)\b',text,re.I)
                or re.search(r"\b(?:if|maybe|might|could|would|not|no|suggested|thinking)\b|\?",text,re.I)):
            continue
        found = [(name,routes) for name,(pattern,routes) in PRODUCTS.items() if re.search(pattern,text,re.I)]
        routes = set(re.findall(r'\b(IM|SC|SQ|IV)\b',text.upper()))
        routes = {'SC' if route == 'SQ' else route for route in routes}
        if len(found)!=1 or len(routes)!=1:
            state = unknown
            continue
        name, allowed = found[0]
        route = next(iter(routes))
        if route not in allowed:
            state = dict(unknown, reason='Reported route conflicts with reviewed product route.')
            continue
        state = {'status':'explicit_user_report_only', 'product':name, 'route':route,
                 'evidence':observation, 'regimen_authorized':False}
    return state


def pending_plan_reply(question, context):
    """Stop patient injection allocation before a model call when unverified.

    Red flags, completed treatment reports, reactions and compatibility questions
    keep the evidence-aware clinical path. General educational questions stay there
    too. No source citation is needed for this request for missing user facts.
    """
    if not context['topics']['injection'] or not any(re.search(
            r'\b(?:bull|calf|cow|steer|heifer|animal|him|her|his)\b',o['text'],re.I)
            for o in context['observations']):
        return None
    if any(context['reported_emergency'].get(key) is True for key in ('down','bloat','breathing_distress','unable_to_rise')):
        return None
    if re.search(r'\b(?:swoll\w*|breath\w*|bleed\w*|down|collapse\w*|reaction|overdose|gave|injected|already|together|compatible|after|cannot rise|can.t get up)\b',question,re.I):
        return None
    if re.search(r'\b(?:did (?:I|we)|have (?:I|we)|actually (?:used|given|administered)|reported (?:giving|using))\b',question,re.I):
        return None
    if not re.search(r'\b(?:neck|shoulder|hip|needle|straight in|injection sites?|good location|how often|how many cc|how much|reuse|20/20)\b',question,re.I):
        return None
    readiness = context.get('injection_readiness') or injection_readiness(context)
    if readiness['status'] != 'unverified':
        if re.search(r'\b(?:how often|how many cc|how much|total|leftover|20/20|split|divide)\b',question,re.I):
            return {'answer':
                "You reported " + readiness['product'] + " and the " + readiness['route'] + " route. "
                "That does not establish the dose, repeat interval, indication or suitability for this animal. "
                "What exact regimen did the treating veterinarian prescribe? I cannot choose or allocate "
                "a patient dose from the product and route alone.", 'source_ids':[]}
        return None
    return {'answer':
        "I haven't confirmed the exact product and intended route for this animal, so I can't allocate "
        "injections or approve a needle, site, total dose or repeat schedule. What exact product and strength "
        "does the label show, and which route has your vet prescribed? An amount per side is not necessarily "
        "one injection site. General IM guidance does not establish how an IV product should be given.",
        'source_ids':[]}


BOUNDARY_RULES = '''
PATIENT INJECTION BOUNDARY:
Use injection_readiness only as quoted user evidence, not a prescription or a
completed-treatment record. If unverified, explain conditional label facts only;
do not allocate this animal's total across sites, approve needle/site placement,
or open with 'yes' approving an IM technique before product and route are known.
Even an explicit user report does not establish dose, indication or suitability.
A per-side allocation does not establish a single site. Ask rather than rewriting.
No treatment given does not imply time is available or that waiting is safe.
Never say 'you have time' or 'nothing is lost by waiting' on that basis. Report
what is unknown about the animal and assess current signs independently.
'''
