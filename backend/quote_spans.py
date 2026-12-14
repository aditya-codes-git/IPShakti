"""Deterministic source spans: models select IDs rather than retyping quotations."""
import re

from pydantic import BaseModel, Field

from .models import Evidence, GeneratedAnswer, GeneratedClaim, PlannedGeneratedAnswer, PlannedGeneratedClaim


class SpanClaim(BaseModel):
    text: str = Field(min_length=5, max_length=1600)
    evidence_ids: list[str] = Field(min_length=1, max_length=4)
    supporting_quote_id: str


class SpanAnswer(BaseModel):
    claims: list[SpanClaim] = Field(default_factory=list, max_length=5)
    limitations: list[str] = Field(default_factory=list, max_length=5)
    abstain: bool = False


class SelectedSpanClaim(BaseModel):
    text: str = Field(min_length=5, max_length=1600)
    supporting_quote_id: str


class SelectedSpanAnswer(BaseModel):
    claims: list[SelectedSpanClaim] = Field(max_length=5)
    limitations: list[str] = Field(max_length=0)
    abstain: bool


class PlannedSpanClaim(SelectedSpanClaim):
    issue_ids: list[str] = Field(min_length=1, max_length=2)


class PlannedSpanAnswer(SelectedSpanAnswer):
    claims: list[PlannedSpanClaim] = Field(max_length=8)


def resolve_planned_answer(answer, spans, issue_ids):
    claims = []
    for claim in answer.claims:
        if claim.supporting_quote_id not in spans or not set(claim.issue_ids) <= set(issue_ids):
            raise ValueError('Unknown source span or issue ID.')
        source_id, quote = spans[claim.supporting_quote_id]
        claims.append(PlannedGeneratedClaim(text=claim.text, evidence_ids=[source_id], supporting_quote=quote, issue_ids=claim.issue_ids))
    return PlannedGeneratedAnswer(claims=claims, limitations=[], abstain=answer.abstain)


def resolve_selected_answer(answer: SelectedSpanAnswer, spans):
    claims = []
    for claim in answer.claims:
        if claim.supporting_quote_id not in spans:
            raise ValueError('Unknown source span.')
        source_id, _ = spans[claim.supporting_quote_id]
        claims.append(SpanClaim(text=claim.text, evidence_ids=[source_id], supporting_quote_id=claim.supporting_quote_id))
    return resolve_answer(SpanAnswer(claims=claims, limitations=answer.limitations, abstain=answer.abstain), spans)


def source_spans(text: str) -> list[str]:
    """Partition text in order, retaining exact source substrings and all conditions."""
    # A semicolon within an enumerated rule can separate alternatives governed
    # by the same qualification. Keep compact lists verbatim under the span cap.
    if len(text)<=1400 and re.search(r';\s*(?:\([a-z0-9]+\)|provided\s+that\b)', text, re.I):
        return [text.strip()]
    # Keep a short enumerated sentence intact even inside a long section.
    # Only split an oversized enumeration at a semicolon or a word boundary.
    boundaries = [0] + [m.end() for m in re.finditer(
        r'(?:\.|;(?!\s*(?:(?:and|or)\s+)?\([a-z0-9]+\)))(?=\s)', text, re.I)] + [len(text)]
    intervals = []
    start = 0
    for end in boundaries[1:]:
        if end <= start or len(text[start:end].strip()) < 40:
            continue
        intervals.append((start, end))
        start = end
    if start < len(text):
        if intervals:
            intervals[-1] = (intervals[-1][0], len(text))
        else:
            intervals.append((0, len(text)))
    spans = []
    for start, end in intervals:
        while end - start > 1400:
            boundary = text.rfind(';', start + 700, start + 1399) + 1
            if not boundary:
                boundary = text.rfind(' ', start + 700, start + 1200)
            if boundary < 0:
                boundary = start + 1200
            spans.append(text[start:boundary].strip())
            start = boundary
        tail = text[start:end].strip()
        if tail:
            spans.append(tail)
    return spans


def prompt_source(source: Evidence, ident: str):
    """Keep all legal text and applicable context; omit operational metadata."""
    packet = {key: getattr(source, key) for key in ('title', 'locator', 'text', 'jurisdiction', 'version', 'checked_on')}
    packet['id'] = ident
    packet['review_status'] = source.review_status
    context = {key: source.provenance[key] for key in ('effective_from', 'effective_until', 'dates_verified') if key in source.provenance}
    tables = []
    ocr_pages = []
    for table in source.provenance.get('tables', []):
        if table.get('review_state') != 'legal_reviewed' or 'artifact' not in table:
            continue
        artifact = table['artifact']
        # OCR geometry is useful in source review, not a second copy of every
        # already supplied quote row in the model prompt. Never omit cells whose
        # exact text is absent from the passage; normal structured tables remain.
        if (artifact.get('extraction_method', '').startswith('Windows.Media.Ocr')
                and artifact.get('cells') and all(cell['text'] in source.text for cell in artifact['cells'])):
            ocr_pages.append(artifact['page'])
        else:
            tables.append(artifact)
    if tables:
        context['reviewed_tables'] = tables
    if ocr_pages:
        context['reviewed_ocr_pages'] = sorted(set(ocr_pages))
    if context:
        packet['provenance'] = context
    return packet


def quote_packet(evidence: list[Evidence]):
    packet, spans = [], {}
    for number, source in enumerate(evidence, 1):
        segments = []
        for index, text in enumerate(source_spans(source.text), 1):
            ident = f'e{number}q{index}'
            spans[ident] = (source.id, text)
            segments.append({'quote_id': ident, 'text': text})
        # Segments replace the body instead of duplicating it. They remain in
        # original order so the model sees governing conditions and exceptions.
        item = prompt_source(source, f'e{number}')
        item.pop('text')
        packet.append({**item, 'passage_segments': segments})
    return packet, spans


def resolve_answer(answer: SpanAnswer, spans: dict[str, tuple[str, str]]) -> GeneratedAnswer:
    claims = []
    for claim in answer.claims:
        if claim.supporting_quote_id not in spans:
            raise ValueError('Unknown source span ID')
        ident, quote = spans[claim.supporting_quote_id]
        if ident not in claim.evidence_ids:
            raise ValueError('Source span belongs to a different cited passage')
        claims.append(GeneratedClaim(text=claim.text, evidence_ids=claim.evidence_ids, supporting_quote=quote))
    return GeneratedAnswer(claims=claims, limitations=answer.limitations, abstain=answer.abstain)
