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
