"""Product-independent assessment intent and source requirements.

Facts select research pathways, never legal categories or eligibility. This
module contains no product names and does not activate new source material.
"""
import re

from .models import ProductFacts


def category_request(question):
    if (re.search(r'\b(?:patent|trademark|trade mark|copyright|design right)\b',question,re.I)
            and not re.search(r'\b(?:regulat\w*|aahara|food|cosmetic|drug|medicine|phytopharmaceutical|nutraceutical)\b',question,re.I)):
        return False
    return bool(re.search(r'\b(?:classif\w*|categor(?:y|ies)|regulatory route|fall\w* under|'
        r'qualif\w* as|call(?:ing)? it|sell\b.{0,60}\bas|market\b.{0,60}\bas)\b', question, re.I))


def fact_topics(question, facts: ProductFacts):
    """Use explicit product intent only for regulatory tasks, not every IP question."""
    if not (category_request(question) or re.search(r'\b(?:label\w*|packag\w*|packet|claims?)\b', question, re.I)):
        return []
    if facts.intended_use == 'food':
        return ['food']
    if facts.intended_use in ('medicine', 'cosmetic'):
        return ['ayush']
    return []


def category_path(question, facts: ProductFacts):
    """Required evidence concepts; these are not conclusions about the product."""
    q = question.casefold()
    if not category_request(question) and not re.search(r'\b(?:cosmetics?|nutraceuticals?|phytopharmaceuticals?)\b',q):
        return None
    if facts.intended_use == 'cosmetic' or re.search(r'\bcosmetics?\b', q):
        return 'cosmetic'
    if re.search(r'\bnutraceuticals?\b', q):
        return 'nutraceutical'
    if facts.intended_use == 'food':
        return 'food'
    if facts.formulation_basis == 'purified_fraction' or 'phytopharmaceutical' in q:
        return 'phytopharmaceutical'
    if facts.formulation_basis == 'new' or re.search(r'\b(?:new|non.classical) drug\b', q):
        return 'new_drug'
    if facts.formulation_basis == 'authoritative_modified':
        return 'proprietary'
    if facts.formulation_basis == 'authoritative_unchanged':
        return 'classical'
    return 'unresolved'


def assessment_brief(question, facts: ProductFacts):
    """A bounded research contract for generation, not an extra inference call."""
    path = category_path(question, facts) if category_request(question) else None
    if path is None:
        return None
    return {'task':'provisional_product_assessment', 'research_path':path,
        'user_reported_facts':facts.model_dump(),
        'requirements':[
            'Explain the governing criteria only from supplied issue evidence.',
            'Separate the user statement from proof that every legal criterion is met.',
            'Preserve intended use, formulation method, exceptions and missing evidence.',
            'Do not equate a new Ayurvedic formulation with a new-drug category in another regime without evidence establishing applicability.',
            'Identify unresolved requirements and relevant official next steps.',
            'Do not infer a category from the product name, botanical ingredients or a similar recipe.',
        ], 'unknown_facts':[field for field,value in facts.model_dump().items() if value=='unknown'],
        'decision_boundary':'No approval, eligibility, licence or patentability determination.'}


# These are intake discriminators. Only sealed clauses can supply legal evidence.
ROUTES = {
    'classical': ('text_edition','method_changed','ingredient_substitution','new_indication'),
    'proprietary': ('listed_ingredients','method_changed','ingredient_substitution','new_indication'),
    'new_drug': ('innovation','new_indication','administration','safety_evidence'),
    'phytopharmaceutical': ('standardised','constituents','administration','safety_evidence'),
    'food': ('food_type','recipe_source','listed_ingredients','method_changed'),
    'cosmetic': ('function','presentation','ingredient_review'),
    'research': ('research_purpose',),
    'unresolved': (),
}
ABS = ('actor','control','resource','origin','source','community_knowledge','access_date',
       'use','commercial_use','transfer','ip_stage')
IP = ('asset','prior_disclosure','collaborators','traditional_basis')
MARKETING = ('presentation','proposed_wording','confirmed_label')


def assess(legacy, supplied, focus='product'):
    """Build a fresh checklist. No previous claims or regulatory decisions are inputs."""
    facts = {k:v for k,v in legacy.model_dump().items() if v!='unknown'}
    facts.update(supplied)
    use = facts.get('intended_use','unknown')
    basis = facts.get('formulation_basis','unknown')
    claims = facts.get('therapeutic_claims','unknown')
    route = 'unresolved'
    next_fields = []
    if use=='unknown':
        next_fields = ['intended_use']
    elif use=='research':
        route = 'research'
    elif use in ('food','cosmetic'):
        if claims=='no':
            route = use
        elif claims=='unknown':
            next_fields = ['therapeutic_claims']
    elif use=='medicine':
        route = {'authoritative_unchanged':'classical','authoritative_modified':'proprietary',
                 'purified_fraction':'phytopharmaceutical','new':'new_drug'}.get(basis,'unresolved')
        if basis=='unknown':
            next_fields = ['formulation_basis']
        if route=='classical' and any(facts.get(k)=='yes' for k in ROUTES[route][1:]):
            route = 'unresolved'
        if route=='phytopharmaceutical' and facts.get('standardised')=='no':
            route = 'unresolved'
        if route=='proprietary' and facts.get('listed_ingredients')=='no':
            route = 'unresolved'
    abs_fields = list(ABS)
    if facts.get('transfer')=='yes':
        abs_fields.append('recipient')
    if facts.get('source')=='cultivated':
        abs_fields.append('origin_certificate')
    groups = {'product':next_fields or ROUTES[route], 'abs':abs_fields, 'ip':IP,
              'marketing':MARKETING if use!='research' else ('commercial_use',)}
    checks = {key:dict(status='coverage_gap',missing=[f for f in fields
              if facts.get(f,'unknown')=='unknown']) for key,fields in groups.items()}
    questions = [f for f in groups[focus] if f not in facts][:4]
    return dict(version=2,route=route,facts=facts,checks=checks,questions=questions,claims=[],focus=focus)
