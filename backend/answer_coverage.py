"""Conservative issue accounting. Citation presence is never certified completeness."""
import re
from .models import IssueCoverage


def claim_key(claim):
    typography = str.maketrans({'‘':"'",'’':"'",'“':'"','”':'"'})
    quote = ' '.join(claim.supporting_quote.translate(typography).casefold().split())
    return (claim.text, tuple(dict.fromkeys(claim.evidence_ids)), quote)


def ordered_claims(issues, claims, assignments):
    """Group new verified output by issue; saved claim indices use this final order."""
    order={issue.id:index for index,issue in enumerate(issues)}
    return sorted(claims,key=lambda claim:min((order[i] for i in assignments.get(claim_key(claim),[]) if i in order),default=len(order)))


def issue_coverage(issues, metadata, claims, assignments, deferred=(), evidence=()):
    result = []
    for issue, retrieval in zip(issues, metadata):
        allowed = set(retrieval['evidence_ids'])
        indices = [index for index, claim in enumerate(claims)
                   if issue.id in assignments.get(claim_key(claim), []) and allowed.intersection(claim.evidence_ids)]
        ids = list(dict.fromkeys(eid for index in indices for eid in claims[index].evidence_ids if eid in allowed))
        if not allowed:
            status, note = 'coverage_gap', 'No suitable passage for this issue was selected within the current source and context limits.'
        elif not indices:
            status, note = 'not_answered', 'Sources were retrieved, but no explanation for this issue passed all answer checks.'
        elif retrieval['missing_anchors']:
            status, note = 'partial', 'Some requested source provisions were not retrieved: ' + ', '.join(retrieval['missing_anchors']) + '.'
        elif issue.individual_decision:
            status, note = 'needs_information', 'General category rules only. Your recipe, authoritative text reference, relevant schedules and any required approvals have not been established.'
        elif issue.id == 'food_labels':
            status, note = 'partial', 'Selected Ayurveda Aahara labelling rules only. The complete general labelling regulations and actual pack compliance were not checked.'
            source_text = ' '.join(source.text for source in evidence if source.id in allowed)
            explanation = ' '.join(claims[index].text for index in indices)
            missing = [title for title, pattern in (
                ('logo', r'\blogo\b'), ('dietary-use warning', r'only\s+for\s+dietary\s+use'),
                ('varied-diet statement', r'varied\s+diet'), ('child-safety storage statement', r'\bchildren\b'),
                ('oral-consumption statement', r'\boral\b'), ('precautionary warnings', r'precaution\w*'),
            ) if re.search(pattern, source_text, re.I) and not re.search(pattern, explanation, re.I)]
            if missing:
                note += ' Topics present in the selected provision but not discussed in these paragraphs: ' + ', '.join(missing) + '. Check the linked original provision.'
        elif issue.id == 'food_recipe':
            status, note = 'partial', 'A listed recipe is not approval of your formulation. Ingredients, preparation, precautions and applicable requirements still need comparison. Search results are not an exhaustive list check.'
        elif issue.id == 'food_claims':
            status, note = 'partial', 'Selected claim rules were explained. The exact proposed wording and any required evidence or claim approval have not been cleared.'
            if issue.proposed_wording:
                note = 'Your proposed wording, “' + issue.proposed_wording + '”, has not been cleared by this answer. Check the cited claim rules and any required evidence or approval before using it.'
        else:
            status, note = 'supported_points', 'Verified points address this issue; exhaustive coverage and individual legal applicability are not certified.'
        result.append(IssueCoverage(id=issue.id, title=issue.title, status=status, note=note, claim_indices=indices, evidence_ids=ids))
    if deferred:
        result.append(IssueCoverage(id='additional_issues', title='Additional requested issues', status='coverage_gap',
            note='The bounded issue planner did not process: ' + '; '.join(deferred) + '. Ask these separately.'))
    return result
