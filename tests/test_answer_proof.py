from types import SimpleNamespace

import pytest

from backend.answering.pipeline import numeric_support
from backend.answering.proof import ProofAudit, SpanRef, accepted_proof, standalone_conclusion


def finding(claim, span=0, *, rule="proved", application="follows"):
    return {"claim": claim, "rule": rule, "application": application,
            "proof": [{"source": 0, "span": span}]}


def audit(*findings, conflicts=(), language_correct=True):
    return ProofAudit.model_validate({"findings": findings, "conflicts": conflicts,
                                      "language_correct": language_correct})


def test_audit_cannot_rescue_claim_with_an_uncited_span():
    claims = {0: [SpanRef(source=0, span=0)], 1: [SpanRef(source=0, span=1)]}
    result = audit(finding(0, 1), finding(1, 1))
    assert list(accepted_proof(result, claims, [{0: "A heading", 1: "The rule"}])) == [1]


def test_rejected_claim_does_not_discard_independently_proved_claim():
    claims = {0: [SpanRef(source=0, span=0)], 1: [SpanRef(source=0, span=1)]}
    result = audit(finding(0, rule="contradicted"), finding(1, 1),
                   conflicts=[{"claims": [0, 1]}])
    assert list(accepted_proof(result, claims, [{0: "Wrong proof", 1: "The rule"}])) == [1]


def test_conflict_cannot_publish_two_incompatible_claims():
    claims = {0: [SpanRef(source=0, span=0)], 1: [SpanRef(source=0, span=1)]}
    result = audit(finding(0), finding(1, 1), conflicts=[{"claims": [0, 1]}])
    assert not accepted_proof(result, claims, [{0: "First rule", 1: "Second rule"}])


def test_duplicate_or_wrong_language_findings_fail_closed():
    claims = {0: [SpanRef(source=0, span=0)]}
    sources = [{0: "The rule"}]
    assert not accepted_proof(audit(finding(0), finding(0)), claims, sources)
    assert not accepted_proof(audit(finding(0), language_correct=False), claims, sources)


@pytest.mark.parametrize(("claim", "quote", "supported"), [
    ("शुल्क १८० दिवसांत भरा.", "Pay the fee within one hundred and eighty days.", True),
    ("Pay within 80 days.", "Pay the fee within one hundred and eighty days.", False),
    ("Pay within 185 days.", "Pay within one hundred eighty-five days.", True),
    ("Pay within 185 months.", "Pay within one hundred eighty-five days.", False),
    ("Pay within 1,215 days.", "Pay within one thousand two hundred fifteen days.", True),
    ("The rate is 2.50%.", "The rate is 2.5 per cent.", True),
    ("The rate is 25%.", "The rate is 2.5 per cent.", False),
])
def test_numeric_citation_support_preserves_the_whole_amount_and_unit(claim, quote, supported):
    assert numeric_support(claim, quote, SimpleNamespace(locator="Rule 2", text=quote)) is supported


@pytest.mark.parametrize("text", [
    "Yes. The filing route covers the application.",
    "नाही. ही परवानगी लागू आहे.",
    "What licence must I get?",
])
def test_rejects_detached_polarity_and_question_echoes(text):
    assert not standalone_conclusion(text)


def test_accepts_direct_legal_negation():
    assert standalone_conclusion("No separate licence is required for this activity.")
