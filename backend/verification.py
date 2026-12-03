import re

from .models import Evidence, GeneratedAnswer, VerifiedClaim


def normalize(text: str) -> str:
    return ' '.join(text.split()).casefold()


def pinpoint_supported(locator: str, source: Evidence) -> bool:
    parent = re.match(r'(section|article|rule)\s+(\d+)', locator, re.I)
    source_parent = re.match(r'(section|article|rule)\s+(\d+)', source.locator, re.I)
    if not parent or not source_parent or tuple(x.lower() for x in parent.groups()) != tuple(x.lower() for x in source_parent.groups()):
        return False
    # Allow a cited article's actual numbered paragraphs without inventing a new
    # pinpoint. Structural existence still does not establish claim entailment.
    subparts = re.findall(r'\(([a-z0-9]+)\)', locator, re.I)
    text = normalize(source.locator + ' ' + source.text)
    return all(re.search(r'\(\s*' + re.escape(part.lower()) + r'\s*\)', text) for part in subparts)


def verify(answer: GeneratedAnswer, evidence: list[Evidence]) -> tuple[list[VerifiedClaim], list[str]]:
    """Citation and quote integrity, NOT proof that the claim logically follows."""
    if answer.abstain:
        return [], ['The model reported insufficient evidence.']
    packet = {e.id: e for e in evidence}
    verified, errors = [], []
    for claim in answer.claims:
        ids = list(dict.fromkeys(claim.evidence_ids))
        if not ids or any(i not in packet for i in ids):
            errors.append('An answer referenced a source outside the retrieved evidence.'); continue
        quote = normalize(claim.supporting_quote)
        if not quote or not any(quote in normalize(packet[i].text) for i in ids):
            errors.append('A supporting quote could not be matched to its cited passage.'); continue
        if re.search(r'https?://', claim.text):
            errors.append('Unverified links were removed from the answer.'); continue
        # Prevent a model from attaching a real quote to an invented statutory locator.
        locators = re.findall(r'\b(?:section|article|rule)\s+\d+(?:\s*\([a-z0-9]+\))*', claim.text, re.I)
        if any(not any(pinpoint_supported(loc, packet[i]) for i in ids) for loc in locators):
            errors.append('A legal pinpoint did not match the cited passage.'); continue
        verified.append(VerifiedClaim(text=claim.text, evidence_ids=ids, supporting_quote=claim.supporting_quote))
    # Fail the entire answer if any material claim fails rather than silently showing an incomplete answer.
    return ([], errors) if errors else (verified, [])
