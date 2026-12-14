"""Bounded retrieval intents, not legal conclusions or a model-powered router."""
from dataclasses import dataclass, replace
import re
import unicodedata

from .models import ProductFacts


@dataclass(frozen=True)
class Issue:
    id: str
    title: str
    topic: str
    focus: str
    anchors: tuple[str, ...] = ()
    individual_decision: bool = False
    proposed_wording: str = ''
    source_terms: tuple[str, ...] = ()
    definition_term: str = ''
    source_kinds: tuple[str, ...] = ()
    source_query: str = ''
    requested: bool = False
    primary: bool = True


NUMBER = r'\d+[a-z]*(?:\.\d+)?(?:\s*\([a-z0-9]+\))*'
REFERENCE = re.compile(r'\b(section|article|rule|regulation|guideline)s?\s+(' + NUMBER + ')', re.I)
CONTINUATION = re.compile(r'\s*(?:,\s*(?:and\s+|or\s+)?|(?:and|or|&)\s+)(' + NUMBER + r')', re.I)


def requested_references(question):
    """Capture named provisions before topic templates can replace the user's request."""
    references = []
    for match in REFERENCE.finditer(question):
        kind = match[1].capitalize()
        number, end = match[2], match.end()
        while True:
            references.append(kind + ' ' + re.sub(r'\s+', '', number).lower())
            following = CONTINUATION.match(question,end)
            if not following:
                break
            number, end = following[1], following.end()
    return list(dict.fromkeys(references))


def merge_rankings(original, expanded):
    """Reserve the first slot for the original question, then alternate distinct results."""
    from itertools import zip_longest
    seen = {}
    for pair in zip_longest(original, expanded):
        for source in pair:
            if source is not None:
                seen.setdefault(source.id, source)
    return list(seen.values())


def issue_query(issue, question):
    if issue.requested:
        return issue.anchors[0]
    focus=issue.title if issue.focus.strip()==question.strip() else issue.focus
    return question + '\nFocus: ' + focus


def active_request(question):
    """Separate the current task from internally attached subject/history text."""
    parts = re.split(r'\n(?:Current request|Current user follow-up|Current user message \(verbatim\)):\s*',question)
    current = parts[-1].strip()
    from .conversation_memory import simplification_request
    if simplification_request(current) and len(parts)>1:
        # Simplification preserves the most recent substantive request.
        current=parts[-2].strip()
    return current


def definition_evidence(source, term):
    pattern=re.escape(term).replace(r'\ ',r'\s+')
    return bool(re.search(pattern+r'''[\s"“”‘’'\[\]()0-9-]{0,30}(?:means|includes|is defined)\b''',source.text,re.I))


def recipe_requested(source, question):
    """A shared ingredient or vector neighbour is not a named recipe match."""
    if not re.match(r'Recipe\s+\d',source.locator,re.I):
        return True
    current=active_request(question)
    if re.search(r'\b(?:examples? of|show (?:some )?recipes|list (?:some )?recipes|which recipes|what recipes)\b',current,re.I):
        return True
    number=re.match(r'Recipe\s+(\d+(?:\.\d+)?)',source.locator,re.I)[1]
    if re.search(r'\brecipe\s+'+re.escape(number)+r'\b',question,re.I):
        return True
    parts=re.split(r'\s*·\s*',source.locator)
    if len(parts)<2:
        return False
    name=parts[1]
    names=[re.sub(r'\([^)]*\)','',name).strip(), *re.findall(r'\(([^)]+)\)',name)]
    def folded(text):
        return ' '.join(''.join(c for c in unicodedata.normalize('NFKD',text) if not unicodedata.combining(c)).casefold().split())
    question=folded(question)
    return any(len(term)>=4 and re.search(r'(?<!\w)'+re.escape(term)+r'(?!\w)',question)
               for term in map(folded,names))


def quoted_wording(question):
    quotes = re.findall(r'["“]([^"”]{3,200})["”]|[‘]([^’]{3,200})[’]', question)
    return sorted((next(part for part in quote if part) for quote in quotes), key=len)


def plan_issues(question, topics, *, recipe_catalog=False, facts=None, objective='other', original=None):
    focus_question=active_request(question)
    q = focus_question.lower()
    issues = []
    refs = requested_references(focus_question)
    explicit = {int(value) for value in re.findall(r'\bregulations?\s+(\d+)\b', q)}
    from .assessment import category_path
    nutraceutical = 'food' in topics and category_path(question, facts or ProductFacts()) == 'nutraceutical'
    if nutraceutical:
        issues.append(Issue('food_nutraceutical', 'Nutraceutical category requirements', 'food',
            'nutraceutical definition category composition exclusions requirements food supplement',
            individual_decision=True, source_terms=('nutraceutical',)))
    if 'food' in topics and (not nutraceutical or re.search(r'ayurveda\s+aahara', q)):
        from .classification import needs_product_facts
        definition = bool(re.search(r'^(?:what\s+(?:is|are)\s+(?:the\s+)?ayurveda\s+aahara\b|define\s+(?:the\s+term\s+)?ayurveda\s+aahara\b|what\s+does\s+ayurveda\s+aahara\s+mean\b)',q)) and not needs_product_facts(focus_question)
        purpose = bool(re.search(r'\b(?:significance|importance|purpose|why.*matter|simpler|simple (?:everyday )?(?:terms|words)|plain language)\b', q))
        if definition and 'ayurveda aahara' in question.casefold():
            issues.append(Issue('food_category', 'Meaning of Ayurveda Aahara', 'food',
                'Ayurveda Aahara Regulation 2 definition food authoritative books Schedule A exclusions',definition_term='Ayurveda Aahara'))
            if re.search(r'\bcategor(?:y|ies)\b|\bclassification requirements\b',q):
                issues.append(Issue('food_categories', 'Category requirements under Regulation 3', 'food',
                    'Ayurveda Aahara Regulation 3 categories and requirements', ('Regulation 3',)))
        elif purpose:
            issues.append(Issue('food_scope', 'Purpose and scope of Ayurveda Aahara', 'food',
                'Ayurveda Aahara Regulation 2 purpose scope food category authoritative recipes ingredients exclusions intended purpose dietary use',
                ('Regulation 2',)))
        elif re.search(r'category|qualif|classif|ingredient|recipe|formulat|sell|what is|defin', q) or explicit.intersection({2,3}):
            issues.append(Issue('food_category', 'Product category and recipe requirements', 'food',
                'Ayurveda Aahara definition authoritative books recipes ingredients categories Schedule A Schedule B Regulation 2 Regulation 3',
                ('Regulation 2', 'Regulation 3'), bool(re.search(r'\b(my|i|we|our)\b', q))))
        elif 'ayush' in topics and re.search(r'\b(?:different|difference|compare|distinguish)\b',q):
            issues.append(Issue('food_category','Food category distinction','food',
                'Ayurveda Aahara definition food exclusions Ayurvedic drugs',definition_term='Ayurveda Aahara'))
        claims_focus=re.sub(r'\b(?:no|without|not making)\s+(?:any\s+)?(?:health|disease|therapeutic)\s+claims?\b','',q)
        if re.search(r'claim|diabet|disease|treat|cure|prevent|manage|risk reduction', claims_focus) or explicit.intersection({8,9}):
            issues.append(Issue('food_claims', 'Proposed wording and disease-related claims', 'food',
                'Ayurveda Aahara disease treatment prevention cure health claims disease risk reduction approval Regulation 8 Regulation 9',
                ('Regulation 8', 'Regulation 9'), proposed_wording=next(iter(quoted_wording(question)), '')))
        if re.search(r'label|print|packet|packag|front.of.pack|logo|warning', q) or explicit.intersection({12,13}):
            issues.append(Issue('food_labels', 'Checks before printing the label', 'food',
                'Ayurveda Aahara labelling display product name logo dietary warning declaration Regulation 12 Regulation 13',
                ('Regulation 12', 'Regulation 13')))
        if recipe_catalog and (re.search(r'\b(?:recipe|recipes|listed|listing|category\s+a)\b|\blist\b.*aahara', q)
                or any(issue.id=='food_category' and issue.individual_decision for issue in issues)):
            issues.append(Issue('food_recipe', 'Official recipe listing and formulation comparison', 'food',
                'FSSAI order 25 July 2025 Category A Ayurveda Aahara recipe name ingredients preparation authoritative reference listing inclusion unlisted products',
                source_kinds=(r'Recipe\s+\d',r'Order paragraph\s+\d'),source_query=question))
    from .domain_scope import DIRECTORY
    for topic in topics:
        if topic in DIRECTORY:
            if not refs or len(topics)>1:
                title = DIRECTORY[topic][0]
                # Give each right its own retrieval vocabulary while retaining
                # the entire user question in the independent search lane.
                from .research_scope import IP_DOMAINS
                focus=question
                if topic in IP_DOMAINS and len(topics)>1:
                    focus=title + ' ' + {
                        'rights':'meaning subject matter scope exclusive right',
                        'eligibility':'requirements for protection registration criteria exclusions',
                    }.get(objective,'protected subject matter')
                issues.append(Issue(topic,title,topic,focus))
            continue
        if topic == 'food' and any(i.topic == topic for i in issues):
            continue
        if topic == 'ayush':
            if re.search(r'\b(?:label\w*|packag\w*|packet)\b', q):
                issues.append(Issue('ayush_labels', 'Medicine or cosmetic labelling requirements', topic,
                    'labelling packing label declarations warnings product requirements',
                    source_terms=('label', 'labelling', 'labeling')))
                from .assessment import category_request
                if not category_request(question):
                    continue
            path = category_path(question, facts or ProductFacts())
            if path is not None:
                if path in ('classical', 'proprietary', 'unresolved', 'new_drug', 'phytopharmaceutical'):
                    issues.append(Issue('ayush_category', 'Medicine category criteria and exclusions', topic,
                        'Section 3(a) Section 3(h)(i) intended use manufactured exclusively formulae authoritative books First Schedule proprietary exclusions parenteral',
                        ('Section 3(a)', 'Section 3(h)(i)'), True,
                        primary=path not in ('new_drug','phytopharmaceutical')))
                requirements = {
                    'cosmetic':('Cosmetic category criteria', 'cosmetic definition intended use cleansing beautifying appearance medicinal claims', ('cosmetic',)),
                    'new_drug':('New or non-classical drug requirements', 'new drug non-classical formulation safety effectiveness regulatory requirements', ('new drug', 'non-classical')),
                    'phytopharmaceutical':('Phytopharmaceutical category requirements', 'phytopharmaceutical definition purified fraction composition standardisation requirements', ('phytopharmaceutical',)),
                }
                if path in requirements:
                    title, focus, terms = requirements[path]
                    issues.append(Issue('ayush_'+path, title, topic, focus, individual_decision=True, source_terms=terms))
                if any(i.topic == topic for i in issues):
                    continue
        focused = []
        from .research_scope import named_resources, SUBJECT_INDEX
        if not refs:
            names=[aliases for aliases,domain in named_resources(original or focus_question) if domain==topic]
            if not names and (objective=='prior_art' or original and original!=focus_question):
                names=[aliases for aliases,domain in named_resources(focus_question) if domain==topic]
            if names:
                for aliases in names:
                    issues.append(Issue(topic+'_resource',aliases[0],topic,' '.join(aliases),source_terms=aliases))
                continue
            subject=SUBJECT_INDEX.get((topic,objective))
            if subject:
                title,description,locator=subject
                # Let the locator rank a candidate via requested_locator_pattern.
                # A predicted objective must never exclude every other passage.
                focused.append(Issue(topic+'_'+objective,title,topic,locator+' '+description))
        if topic == 'biodiversity':
            for ident, title, trigger, focus in (
                ('cultivation','Cultivation records and certificates',r'cultivat|farmers?|certificate of origin','cultivated medicinal plants cultivation records certificate of origin application forms'),
                ('access','Access to biological resources',r'access|biological resources?|sourc\w*','access biological resources applicant nationality conditions authority approval'),
                ('research_transfer','Transfer or licensing of research',r'transfer|licen[cs]\w*|foreign company','transfer results of research foreign company permission conditions authority'),
                ('biodiversity_ip','Biodiversity and intellectual property',r'intellectual.property|\bipr\b|\bpatent','intellectual property rights biological resources patent applicant requirements conditions'),
            ):
                if re.search(trigger, q):
                    focused.append(Issue(ident, title, topic, focus))
        if topic == 'patent' and not re.search(r'\bsection\s+\d', q):
            if objective!='prior_art' and re.search(r'traditional knowledge|old.*(?:recipe|formulation)', q):
                focused.append(Issue('patent_tk', 'Traditional knowledge exclusion', topic, 'Section 3(p) traditional knowledge exclusion conditions', ('Section 3(p)',)))
            if re.search(r'admixture|synerg|combination|mixture', q):
                focused.append(Issue('patent_mixture', 'Mixtures and demonstrated effects', topic, 'Section 3(e) mere admixture aggregation properties combination conditions', ('Section 3(e)',)))
            if re.search(r'disclos|geographical origin|geographic origin', q):
                focused.append(Issue('patent_disclosure', 'Disclosure of biological material', topic, 'Section 10 biological material source geographical origin specification conditions', ('Section 10',)))
        if focused:
            issues.extend(focused)
            continue
        if not refs or len(topics) > 1:
            issues.append(Issue(topic, {'patent':'Patent rules', 'pct':'International filing rules', 'ayush':'Medicine definitions',
                'biodiversity':'Biodiversity requirements', 'food':'Food requirements'}[topic], topic, question))
    requested, deferred = [], []
    for number, ref in enumerate(refs,1):
        candidates = [t for t in topics if ref.split()[0] in {
            'food':('Regulation',), 'biodiversity':('Rule','Regulation','Section'),
            'patent':('Section','Rule','Guideline'), 'ayush':('Section','Rule'), 'pct':('Article','Rule')
        }.get(t,('Section','Rule','Regulation','Article') if t in DIRECTORY else ())]
        if ref == 'Section 3(a)' and not re.search(r'\b(?:patents?|ayush|drugs?|medicines?)\b',q):
            candidates = []
        if len(candidates) != 1:
            deferred.append(f'{ref} (identify the instrument)')
            continue
        topic = candidates[0]
        template = next((i for i in issues if i.topic == topic and ref in i.anchors),None)
        if template:
            issues.remove(template)
            requested.append(replace(template, title='Explain '+ref, anchors=(ref,), requested=True, primary=True))
        else:
            requested.append(Issue(f'{topic}_{number}', 'Explain '+ref, topic, ref, (ref,), requested=True))
    planned = requested + issues
    if deferred:
        return [], deferred + [i.title for i in planned]
    return planned[:5], [i.title for i in planned[5:]]


def stated_facts(question, confirmed):
    """Reuse only explicit current-question intent/claims; never infer recipe eligibility."""
    values = confirmed.model_dump()
    notes = []
    if values['therapeutic_claims'] == 'unknown' and re.search(
            r'\b(?:no|without|not making)\s+(?:any\s+)?(?:disease|therapeutic|health)\s+claims?\b', question, re.I):
        values['therapeutic_claims'] = 'no'
        notes.append('Absence of health or disease claims was read from the user statement; it does not establish product eligibility.')
    if values['intended_use'] == 'unknown':
        for use, pattern in (
            ('cosmetic', r'\b(?:as\s+(?:a\s+)?cosmetic|for\s+(?:skin\s+or\s+hair\s+care|cosmetic\s+use))\b'),
            ('medicine', r'\b(?:as\s+(?:a\s+)?medicine|for\s+medicinal\s+use)\b'),
            ('research', r'\b(?:for\s+research\s+only|as\s+(?:a\s+)?research\s+product)\b'),
        ):
            match = re.search(pattern, question, re.I)
            prefix = question[max(0,match.start()-90):match.start()] if match else ''
            if match and not re.search(r'\b(?:not|never|can|could|may|should|whether|if)\b[^.!?\n]{0,80}$',prefix,re.I):
                values['intended_use'] = use
                notes.append('The stated intended use is a user statement, not proof of regulatory classification.')
                break
    match = re.search(r'\b(?:as\s+)(?:an?\s+)?(?:Ayurveda\s+Aahara|food|dietary\s+(?:food|product))\b', question, re.I)
    if match and values['intended_use'] == 'unknown':
        values['intended_use'] = 'food'
        notes.append('Food marketing intent was read from this question; this does not establish food-category eligibility.')
    if values['formulation_basis'] == 'unknown':
        for basis, pattern in (
            ('authoritative_unchanged', r'\b(?:unchanged|unmodified)\s+(?:(?:authoritative|book|textual)\s+)+(?:recipe|formulation)\b'),
            ('authoritative_modified', r'\b(?:changed|modified)\s+(?:(?:authoritative|book|textual)\s+)+(?:recipe|formulation)\b'),
            ('new', r'\bnew\s+(?:recipe|formulation)\b'),
            ('purified_fraction', r'\bpurified\s+(?:botanical\s+|plant\s+)?fraction\b'),
        ):
            match = re.search(pattern, question, re.I)
            prefix = question[max(0,match.start()-90):match.start()] if match else ''
            if match and not re.search(r'\b(?:not|never|if|whether|suppose|sure|know|is this|is it)\b[^.!?\n]{0,80}$',prefix,re.I):
                values['formulation_basis'] = basis
                notes.append('The described formulation basis is user-reported; the authoritative reference, composition and method have not been verified.')
                break
    for wording in quoted_wording(question):
        if re.search(r'\b(?:not|never|no)\b', wording, re.I):
            continue
        if re.search(r'\b(?:manag\w*|control\w*|treat\w*|cur\w*|prevent\w*)\b.*\b(?:diabetes|disease|cancer|arthritis|hypertension)\b', wording, re.I):
            if values['therapeutic_claims'] == 'unknown':
                values['therapeutic_claims'] = 'yes'
                notes.append('A proposed disease-related claim was read from the quoted wording; whether that wording is permitted still requires review.')
            break
    return ProductFacts(**values), notes


def anchor_matches(source, anchor):
    pattern = re.escape(anchor).replace(r'\ ', r'\s+')
    return bool(re.match(pattern + r'(?![a-z0-9(])', source.locator, re.I))


def select_issue_evidence(issues, groups, max_passages=8, max_characters=18000):
    # Do not substitute a neighbouring drug definition for absent category law.
    # Concept presence is a retrieval requirement, never a claim-support verdict.
    groups = [[source for source in group if (not issue.source_terms or any(
        term.casefold() in source.text.casefold() for term in issue.source_terms))
        and (not issue.definition_term or definition_evidence(source,issue.definition_term))
        and (not issue.source_kinds or any(re.match(kind,source.locator,re.I) for kind in issue.source_kinds))
        and (issue.id!='food_recipe' or recipe_requested(source,issue.source_query))]
        for issue, group in zip(issues, groups)]
    # A purpose follow-up needs the category's scope, not every nearby labelling
    # or manufacturing provision returned by lexical/semantic similarity.
    groups = [(matches if matches else group) if issue.id == 'food_scope' else group
              for issue, group in zip(issues, groups)
              for matches in [[source for source in group if any(anchor_matches(source, anchor) for anchor in issue.anchors)]]]
    # Prune before reserving space. Otherwise discarded neighbours can crowd out a later valid match.
    groups = [[s for s in group if not issue.anchors or issue.id == 'food_scope'
               or any(anchor_matches(s, a) for a in issue.anchors)] for issue,group in zip(issues,groups)]
    selected, seen, characters = [], set(), 0
    def add(source):
        nonlocal characters
        if source.id in seen or len(selected) >= max_passages or characters + len(source.text) > max_characters:
            return
        selected.append(source); seen.add(source.id); characters += len(source.text)
    # Reserve requested anchors before allowing high-scoring generic neighbours.
    for issue, group in zip(issues, groups):
        for anchor in issue.anchors:
            match = next((source for source in group if anchor_matches(source, anchor)), None)
            if match:
                add(match)
    for rank in range(max(map(len,groups),default=0)):
        for group in groups:
            if rank < len(group):
                add(group[rank])
    metadata = []
    for issue, group in zip(issues, groups):
        candidates = {source.id for source in group}
        relevant = [source for source in selected if source.id in candidates]
        metadata.append({'id':issue.id, 'title':issue.title, 'topic':issue.topic,
            'requested_locator':issue.anchors[0] if issue.requested else None,
            'evidence_ids':[source.id for source in relevant],
            'required_concepts':list(issue.source_terms),
            'missing_anchors':[anchor for anchor in issue.anchors if not any(anchor_matches(source, anchor) for source in relevant)]})
    return selected, metadata, characters
