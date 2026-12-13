import re

from .models import Classification, ProductFacts


def classify(facts: ProductFacts) -> Classification:
    """Navigation hints only. No regulatory eligibility or patentability decision."""
    if facts.intended_use == 'unknown':
        return Classification(category='Not yet classified', rationale='Intended use is needed before selecting a product route.', missing_fields=['intended_use'])
    if facts.intended_use == 'research':
        return Classification(category='Research / route unresolved', rationale='Research use alone does not establish a marketed product category.')
    if facts.intended_use in ('food', 'cosmetic') and facts.therapeutic_claims == 'unknown':
        return Classification(category='Classification needs clarification', rationale='Disease-treatment claims can affect the regulatory route.', missing_fields=['therapeutic_claims'])
    if facts.intended_use in ('food', 'cosmetic') and facts.therapeutic_claims == 'yes':
        return Classification(category='Ambiguous product route', rationale='The intended category and therapeutic claims need expert reconciliation; the available facts do not resolve that conflict.')
    if facts.intended_use == 'cosmetic':
        return Classification(category='Cosmetic candidate', rationale='Based on your stated cosmetic use and absence of therapeutic claims. This is an intake hint, not a verified legal classification; ingredients and presentation still require review.')
    if facts.formulation_basis == 'unknown':
        return Classification(category='Classification needs clarification', rationale='The relationship to an authoritative formulation is unknown.', missing_fields=['formulation_basis'])
    if facts.intended_use == 'food':
        return Classification(category='Ayurveda Aahara / food candidate', rationale='Food use requires a separate check of Ayurveda Aahara eligibility versus other food or nutraceutical requirements; this corpus does not establish that eligibility.')
    routes = {
        'authoritative_unchanged': ('Classical formulation candidate', 'You report an unchanged authoritative formulation. The actual text reference and manufacturing details still need verification.'),
        'authoritative_modified': ('Patent or proprietary medicine candidate', 'You report a modified formulation. This regulatory term does not establish ownership of a patent; ingredients and changes need review.'),
        'new': ('New / non-classical drug candidate', 'You report a new formulation. Novelty, safety, efficacy and the appropriate regulatory route are separate questions.'),
        'purified_fraction': ('Phytopharmaceutical candidate', 'You report a purified fraction. This alone is insufficient to establish the legal definition or approval route.'),
    }
    category, reason = routes[facts.formulation_basis]
    return Classification(category=category, rationale=reason)


def needs_product_facts(question: str) -> bool:
    return bool(re.search(r'\b(my|our|can i|can we|i make|we make|i have|we have|i developed|we developed|this (?:product|formulation|cream|tonic|medicine))\b', question.lower()))


def asks_legal_relationship(question: str) -> bool:
    """A general relationship between legal regimes needs no product classification."""
    q = question.lower()
    return (bool(re.search(r'\bpatent\b', q))
            and bool(re.search(r'\b(fssai|aahara|food|label|labelling|labeling|disease claims?)\b', q))
            and bool(re.search(r'\b(automatically|necessarily|by itself|alone|imply|implies)\b', q)))


def route(question: str, jurisdiction: str) -> str:
    q = question.lower()
    if re.search(r'\b(as of|as at|before the amendment|historical|in (?:19|20)\d{2}|latest law|current law)\b', q):
        return 'unsupported'
    if re.search(r'\b(dose|dosage|pregnant|diagnos\w*|symptom\w*|patient|treat my|cure my)\b', q):
        return 'unsupported'
    if re.search(r'\b(fees?|deadline|guarantee|guaranteed|worldwide granted|restricted tkdl|all tkdl records)\b', q):
        return 'unsupported'
    if re.search(r'\b(licen[cs]\w*|export|trademark|trade mark|cosmetic registration|gi registration|exempt\w*|approval|approvals|eligible|eligibility|how much|rate|percentage)\b', q):
        return 'unsupported'
    if jurisdiction == 'International':
        return 'pct' if re.search(r'\b(pct|patent cooperation|international patent|worldwide patent|global patent)\b', q) else 'unsupported'
    # New authorities have deliberately limited explanatory scope. Do not turn a
    # definition or objectives paragraph into a product compliance decision.
    if re.search(r'\b(abs|benefit.sharing|biodiversity|biological diversity|nba)\b', q):
        return 'biodiversity' if re.search(r'\b(objectives?|purpose|why|what is|explain)\b', q) else 'unsupported'
    if re.search(r'\b(fssai|ayurveda aahara|ayurvedic food)\b', q):
        return 'food' if re.search(r'\b(defin\w*|what is|what does|mean|include|exclud\w*|difference)\b', q) else 'unsupported'
    if re.search(r'\b(ayush|ayurvedic drug|classical medicine|classical ayurvedic|patent or proprietary medicine|section 3\(h\))\b', q):
        return 'ayush' if re.search(r'\b(defin\w*|what is|what does|mean|include|exclud\w*|difference|distinguish)\b', q) else 'unsupported'
    if re.search(r'\b(patent|patentable|patentability|traditional knowledge|prior.art|tkdl|section 3|proprietary|protect\w*)\b', q):
        return 'patent'
    return 'unsupported'


def route_topics(question: str, jurisdiction: str, expanded: bool = False, context_topics=(), facts=None) -> list[str]:
    """Enable only the topics backed by the selected release, including mixed questions."""
    if not expanded:
        topic = route(question, jurisdiction)
        return [] if topic == 'unsupported' else [topic]
    q = question.lower()
    if excluded_request(q):
        return []
    # Fee/eligibility/exception words are not a reason to discard an otherwise
    # covered question. Retrieval and claim verification decide what is supportable;
    # they must not invent a current fee or certify individual eligibility.
    topics = []
    if re.search(r'\b(pct|patent cooperation|international patent|worldwide patent|global patent)\b', q):
        topics.append('pct')
    if jurisdiction == 'International':
        return topics or [t for t in dict.fromkeys(context_topics) if t == 'pct']
    if re.search(r'\b(abs|benefit.sharing|biodiversity|biological (?:diversity|resources?)|nba|cultivated medicinal plants|certificate of origin)\b', q):
        topics.append('biodiversity')
    explicit_food = bool(re.search(r'\b(fssai|ayurveda aahara|ayurvedic food|food|juice|herbal tea|dietary|nutraceuticals?)\b', q))
    if explicit_food or (re.search(r'\blabell?ing\b', q) and (facts is None or facts.intended_use not in ('medicine','cosmetic'))):
        topics.append('food')
    proprietary_term = bool(re.search(r'\bpatent\s*(?:or|/)\s*proprietary\s+(?:(?:ayurvedic|siddha|unani)\s+)?(?:medicine|drug)s?\b', q))
    if proprietary_term or re.search(r'\b(ayush|ayurvedic\s+(?:drugs?|medicines?|products?)|classical medicines?|classical ayurvedic|cosmetics?|phytopharmaceuticals?|non.classical drugs?|section 3\(h\))\b', q):
        topics.append('ayush')
    if re.search(r'\b(patent|patentable|patentability|traditional knowledge|prior.art|tkdl|section (?:2|3|6|10|39|48)|inventive step|novelty|protect\w*)\b', q):
        # "patent or proprietary medicine" is a drug-law term, not patent ownership.
        if not proprietary_term or re.search(r'\b(patentability|inventive step|novelty|patent protection|owns?|ownership|granted)\b', q):
            if 'pct' not in topics or re.search(r'\b(indian|india|section|traditional knowledge)\b', q):
                topics.append('patent')
    # A resolved follow-up may say only "before printing the packet". Its
    # conversation subject is a search hint, never legal evidence or permission
    # to bypass the safety/date/jurisdiction exclusions above. Explicit new
    # subjects take precedence over inherited hints.
    if facts is not None:
        from .assessment import fact_topics
        topics.extend(fact_topics(question, facts))
    return list(dict.fromkeys(topics or [t for t in context_topics
        if t in ('patent','ayush','food','biodiversity')]))


def excluded_request(question: str) -> bool:
    q = question.lower()
    return bool(re.search(r'\b(dose|dosage|pregnant|diagnos\w*|symptom\w*|patient|treat my|cure my|restricted tkdl|all tkdl records|latest|current law|as of|as at)\b', q))
