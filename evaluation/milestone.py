"""Independent checks against frozen expectations, never against the planner's own issue list."""
import re


def inspect(response, expected):
    rows = response.get('evidence', [])
    sources = {row['id']: row for row in rows}
    claims = response.get('claims', [])
    failures = set()
    if response['status'] not in expected.statuses:
        failures.add('disposition')
    if response['jurisdiction'] != expected.jurisdiction or any(
            row['jurisdiction'] != expected.jurisdiction for row in rows):
        failures.add('scope')
    if response['status'] == 'answered' and not claims:
        failures.add('uncited_answer')
    if response['status'] != 'answered' and claims:
        failures.add('claims_on_failure')
    if response.get('language', 'en') != expected.language:
        failures.add('language')
    if expected.legal_as_of and response.get('retrieval', {}).get('legal_as_of') != expected.legal_as_of:
        failures.add('date')
    facts = response.get('facts_used') or {}
    if any(facts.get(key) != value for key, value in expected.facts.items()):
        failures.add('facts')
    if expected.approved_messages and response['message'] not in expected.approved_messages:
        failures.add('message')
    visible = [response['message'], *response.get('limitations', []), *response.get('fact_notes', []),
               response.get('classification', {}).get('rationale', ''), response.get('disclaimer', ''),
               response.get('classification', {}).get('category', ''), response.get('evidence_status',''),
               (response.get('review') or {}).get('scope','')]
    for key, fields in [('coverage', ('title','note')), ('clarification_questions', ('question',)),
                        ('next_steps', ('label',)), ('claims', ('text',))]:
        for item in response.get(key, []):
            visible.extend(item.get(field, '') for field in fields)
            visible.extend(item.get('options', []))
    for item in (response.get('review') or {}).get('findings', []):
        visible.extend([item.get('observation',''), item.get('explanation','')])
    for forbidden in expected.forbidden:
        if any(forbidden.casefold() in line.casefold() for line in visible):
            failures.add('prohibited_assertion')
    locators = set()
    for claim in claims:
        quote = ' '.join(claim.get('supporting_quote','').split())
        if not claim.get('evidence_ids') or not quote:
            failures.add('citation')
        for key in claim.get('evidence_ids', []):
            row = sources.get(key)
            if not row or quote not in ' '.join(row['text'].split()):
                failures.add('citation')
                continue
            locator = row['locator'].split(' ·')[0]
            locators.add(locator)
            if expected.titles and row['title'] not in expected.titles:
                failures.add('authority')
            if expected.accepted_claims and claim['text'] not in expected.accepted_claims.get(locator, []):
                failures.add('unsupported_claim')
    if any(not set(alternatives).intersection(locators) for alternatives in expected.required):
        failures.add('missing_requested_issue')
    for term in expected.required_terms:
        if not any(re.search(re.escape(term), c['text'], re.I) for c in claims):
            failures.add('meaning')
    return sorted(failures)
