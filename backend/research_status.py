"""Explain an owned assessment's recorded gaps without inventing new legal claims."""
import re

from .classification import route_topics
from .conversation_memory import compatible_rows, evidence_gap_followup, subject_of
from .followups import new_product


def status_reference(request, rows, question=None):
    question = question or request.question
    sufficiency = bool(re.search(r'\b(?:only|alone|just)\b',question,re.I) and re.search(
        r'\b(?:establish|determine|prove|confirm|classif\w*|categor\w*)\b',question,re.I)
        and re.search(r'\b(?:definition|evidence|source|passage)\b',question,re.I))
    if new_product(question) or not (evidence_gap_followup(question) or sufficiency):
        return None
    compatible = compatible_rows(request, rows)
    # Do not silently jump across a newer, unrelated conversation subject.
    if not compatible:
        return None
    latest = compatible[0]
    latest_context = (latest.get('answer') or {}).get('context') or {}
    product = latest_context.get('product_id') or str(latest['id'])
    assessments=[]
    for row in compatible:
        context = (row.get('answer') or {}).get('context') or {}
        if (context.get('product_id') or str(row['id'])) != product:
            break
        coverage = (row.get('answer') or {}).get('coverage') or []
        if not coverage:
            continue
        explicit = route_topics(question,request.jurisdiction,True)
        topics = (row.get('answer') or {}).get('retrieval',{}).get('topics') or route_topics(subject_of(row),request.jurisdiction,True)
        if explicit and topics and not set(explicit).intersection(topics) and not sufficiency:
            return None
        assessments.append(row)
    return (assessments[0],sufficiency,assessments) if assessments else None


def status_message(reference, sufficiency=False, *, facts_changed=False, release_changed=False, assessments=()):
    answer = reference.get('answer') or {}
    latest={}
    for row in assessments or [reference]:
        for item in (row.get('answer') or {}).get('coverage',[]):
            latest.setdefault(item['id'],item)
    unresolved = [item for item in latest.values() if item.get('status')!='supported_points']
    if not unresolved:
        return 'The last answer recorded no unresolved issue in its limited scope. That does not establish complete product compliance or legal approval.'
    lines = [('Not from the evidence selected so far. That category has not been established by this assessment.' if sufficiency
              else 'Here is what the last assessment left unresolved:')]
    for item in unresolved:
        title = item['title']
        if item['status']=='coverage_gap':
            note = 'The active search did not supply an eligible passage for these criteria. This is a source-evidence gap, not a request to repeat your product details.'
        elif item['status']=='not_answered':
            note = 'Passages were found, but no explanation for this issue passed the answer checks. It remains unanswered.'
        else:
            note = item['note']
        lines.append(f'- {title}: {note}')
    if facts_changed:
        lines.append('Your product facts changed after that assessment; it needs a fresh check.')
    if release_changed:
        lines.append('The source release has changed since that assessment; these are historical research notes.')
    lines.append('This summarizes the recorded research status. No new legal verification or category approval was performed.')
    return '\n\n'.join(lines)
