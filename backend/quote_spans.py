"""Deterministic source spans: models select IDs rather than retyping quotations."""
import re

from pydantic import BaseModel, Field

from .models import Evidence, GeneratedAnswer, GeneratedClaim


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
    limitations: list[str] = Field(max_length=5)
    abstain: bool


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
    boundaries = [0] + [m.end() for m in re.finditer(r'[.;](?=\s)', text)] + [len(text)]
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
            boundary = text.rfind(' ', start + 700, start + 1200)
            if boundary < 0:
                boundary = start + 1200
            spans.append(text[start:boundary].strip())
            start = boundary
        tail = text[start:end].strip()
        if tail:
            spans.append(tail)
    return spans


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
        packet.append({**source.model_dump(exclude={'score', 'text'}), 'passage_segments': segments})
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
