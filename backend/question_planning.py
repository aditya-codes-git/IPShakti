"""Bounded retrieval intents, not legal conclusions or a model-powered router."""
from dataclasses import dataclass
import re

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


def quoted_wording(question):
    quotes = re.findall(r'["“]([^"”]{3,200})["”]|[‘]([^’]{3,200})[’]', question)
    return sorted((next(part for part in quote if part) for quote in quotes), key=len)


def plan_issues(question, topics, *, recipe_catalog=False):
    q = question.lower()
    issues = []
    explicit = {int(value) for value in re.findall(r'\bregulations?\s+(\d+)\b', q)}
    if 'food' in topics:
        if re.search(r'category|qualif|classif|ingredient|recipe|formulat|sell|what is|defin', q) or explicit.intersection({2,3}):
            issues.append(Issue('food_category', 'Product category and recipe requirements', 'food',
                'Ayurveda Aahara definition authoritative books recipes ingredients categories Schedule A Schedule B Regulation 2 Regulation 3',
                ('Regulation 2', 'Regulation 3'), bool(re.search(r'\b(my|i|we|our)\b', q))))
        if re.search(r'claim|diabet|disease|treat|cure|prevent|manage|risk reduction', q) or explicit.intersection({8,9}):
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
                'FSSAI order 25 July 2025 Category A Ayurveda Aahara recipe name ingredients preparation authoritative reference listing inclusion unlisted products'))
    for topic in topics:
        if topic == 'food' and any(i.topic == topic for i in issues):
            continue
        focused = []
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
            if re.search(r'traditional knowledge|old.*(?:recipe|formulation)', q):
                focused.append(Issue('patent_tk', 'Traditional knowledge exclusion', topic, 'Section 3(p) traditional knowledge exclusion conditions', ('Section 3(p)',)))
            if re.search(r'admixture|synerg|combination|mixture', q):
                focused.append(Issue('patent_mixture', 'Mixtures and demonstrated effects', topic, 'Section 3(e) mere admixture aggregation properties combination conditions', ('Section 3(e)',)))
            if re.search(r'disclos|geographical origin|geographic origin', q):
                focused.append(Issue('patent_disclosure', 'Disclosure of biological material', topic, 'Section 10 biological material source geographical origin specification conditions', ('Section 10',)))
        if focused:
            issues.extend(focused)
            continue
        refs = list(dict.fromkeys(re.findall(r'\b(?:section|article|rule|regulation|guideline)\s+\d+[a-z]*(?:\.\d+)?(?:\s*\([a-z0-9]+\))*', question, re.I)))
        if len(topics) == 1 and refs:
            for number, ref in enumerate(refs):
                issues.append(Issue(f'{topic}_{number + 1}', f'Explain {ref}', topic, ref + ' requirements conditions exceptions', (ref,)))
        else:
            issues.append(Issue(topic, {'patent':'Patent rules', 'pct':'International filing rules', 'ayush':'Medicine definitions',
                'biodiversity':'Biodiversity requirements', 'food':'Food requirements'}[topic], topic, question))
    return issues[:5], [i.title for i in issues[5:]]


def stated_facts(question, confirmed):
    """Reuse only explicit current-question intent/claims; never infer recipe eligibility."""
    values = confirmed.model_dump()
    notes = []
    match = re.search(r'\b(?:as\s+)(?:an?\s+)?(?:Ayurveda\s+Aahara|food|dietary\s+(?:food|product))\b', question, re.I)
    if match and values['intended_use'] == 'unknown':
        values['intended_use'] = 'food'
        notes.append('Food marketing intent was read from this question; this does not establish food-category eligibility.')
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
    for rank in range(6):
        for group in groups:
            if rank < len(group):
                add(group[rank])
    metadata = []
    for issue, group in zip(issues, groups):
        candidates = {source.id for source in group}
        relevant = [source for source in selected if source.id in candidates and
                    (not issue.anchors or any(anchor_matches(source, anchor) for anchor in issue.anchors))]
        metadata.append({'id':issue.id, 'title':issue.title, 'topic':issue.topic,
            'evidence_ids':[source.id for source in relevant],
            'missing_anchors':[anchor for anchor in issue.anchors if not any(anchor_matches(source, anchor) for source in relevant)]})
    return selected, metadata, characters
