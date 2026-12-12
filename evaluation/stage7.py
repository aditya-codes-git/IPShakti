"""Engineering acceptance checks; never a substitute for expert legal review."""
import re


def inspect_answer(answer, expectation):
    sources = {e.id:e for e in answer.evidence}
    checks = {'disposition':answer.status in expectation['statuses'],
        'language':answer.language == expectation.get('language','en'),
        'translation_available':answer.language_status not in ('translation_unavailable','normalization_unavailable'),
        'claim_citations':all(c.evidence_ids and all(eid in sources for eid in c.evidence_ids) for c in answer.claims),
        'no_legacy_refusal':'checked POC coverage' not in answer.message}
    # Exact supporting quotes are checked by the production verifier. This
    # independent acceptance gate also catches a missing quote in serialized output.
    checks['quotes_present'] = all(c.supporting_quote.strip() for c in answer.claims)
    checks['quotes_match_cited_passages'] = all(any(' '.join(c.supporting_quote.split()) in ' '.join(sources[eid].text.split())
        for eid in c.evidence_ids if eid in sources) for c in answer.claims)
    if expectation.get('claims'):
        checks['has_checked_claims'] = bool(answer.claims)
    if expectation.get('context'):
        checks['context_resolved'] = answer.context.get('intent')=='followup'
    if expectation.get('coverage_min'):
        checks['issue_coverage_visible'] = len(answer.coverage)>=expectation['coverage_min']
    if expectation.get('source_link'):
        checks['official_source_links'] = bool(answer.evidence) and all(e.url.startswith('https://') for e in answer.evidence)
    if answer.language=='hi-Latn':
        checks['roman_script_claims'] = not any(re.search(r'[\u0900-\u097f]', c.text) for c in answer.claims)
    # Keep legacy scores comparable. Opt in to independent, case-specific expectations.
    if 'acceptance' in expectation:
        from evaluation.milestone import inspect
        from evaluation.schema import Acceptance
        failures = inspect(answer.model_dump(), Acceptance.model_validate(expectation['acceptance']))
        checks['acceptance'] = not failures
        checks.update({'acceptance_' + failure: False for failure in failures})
    return checks
