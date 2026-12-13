"""Retrieval hints only. A named resource must occur in eligible evidence."""
import json
import re
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def resources():
    # Read only public aliases from the bundled release. Never use its text as
    # evidence or infer that any source is currently eligible.
    path = Path(__file__).resolve().parents[1]/'deployment/phase1-corpus.json'
    if not path.exists():
        return {}
    data=json.loads(path.read_bytes())
    topics={s['id']:s['topic'] for s in data['sources']}
    names={}
    for chunk in data['chunks']:
        for name,abbr in re.findall(r'\b((?:[A-Z][a-z]+ ){1,6}[A-Z][a-z]+) \(([A-Z]{3,})\)',chunk['text']):
            if ''.join(word[0] for word in name.split())==abbr:
                names.setdefault((name,abbr),set()).add(topics[chunk['source_id']])
    return {aliases:next(iter(domains)) for aliases,domains in names.items() if len(domains)==1}


def named_resources(text):
    return [(aliases,topic) for aliases,topic in resources().items()
            if any(re.search(r'\b'+re.escape(term)+r'\b',text,re.I) for term in aliases)]


IP_DOMAINS = {'patent','trademark','trade_secret','copyright','design','gi','plant_variety',
              'pct','madrid','hague','budapest'}


def protection_domains(proposed,objective):
    if proposed and proposed[0] in IP_DOMAINS and objective in ('rights','eligibility'):
        return [d for d in proposed if d in IP_DOMAINS]
    return proposed[:1]


# Curated subject index. Locators steer retrieval within a topic, never establish law.
SUBJECT_INDEX = {
    ('patent','rights'): ('Scope of rights', 'Rights of patentees product process conditions', 'Section 48'),
    ('patent','eligibility'): ('Patentability criteria', 'Examination criteria for inventions', 'Guideline 3.3'),
    ('patent','prior_art'): ('Prior art search', 'Prior art examination', 'Guideline 3.3'),
}
