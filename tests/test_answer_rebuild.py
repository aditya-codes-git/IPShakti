from types import SimpleNamespace

import numpy as np
import pytest

from backend.answer_policy import valid_packet
from backend.answering.corpus import ArchiveIndex, Passage
from backend.answering.inference import InferenceUnavailable
from backend.answering.pipeline import AnswerPipeline
from backend.knowledge_models import digest
from backend.models import ChatRequest, Evidence


def evidence(key, scope, text):
    return Evidence(id=key, title="Test source", locator="Section 1", text=text, jurisdiction=scope,
                    url="https://example.org/test", version="test", checked_on="unverified",
                    provenance={"sha256": digest(text)})


QUOTE = "The application must contain a signed declaration."


class Model:
    def __init__(self, draft, audit):
        self.draft = draft
        self.audit = audit
        self.calls = []

    def call(self, phase, instruction, data, schema, deadline, records):
        self.calls.append((phase, data))
        if phase == "plan":
            return schema.model_validate({"kind": "legal", "language": "en", "product_route": "not_requested", "use_quote": None, "clarification": None, "issues": [
                {"title": "Declaration", "query": "signed declaration application", "topics": ["test"]}]})
        if phase == "draft":
            return schema.model_validate({"claims": self.draft})
        if self.audit is None:
            raise InferenceUnavailable("audit")
        return schema.model_validate(self.audit)


def run(draft, audit):
    embedder = SimpleNamespace(encode=lambda queries: np.ones((len(queries), 1024)))
    passages = [Passage(evidence("domestic", "India", QUOTE), "test"),
                Passage(evidence("international", "International", QUOTE), "test")]
    index = ArchiveIndex(passages, embedder, np.ones((2, 1024)))
    model = Model(draft, audit)
    try:
        answer = AnswerPipeline(index, model).answer(ChatRequest(question="And how is it signed?"),
                                                      ["I am filing an application."], {})
    finally:
        index.db.close()
    assert valid_packet(answer.model_dump(), "India")
    assert model.calls[0][1]["prior_user_messages_in_order"] == ["I am filing an application."]
    return answer, model.calls


CLAIM = {"issue": 0, "source": 0, "text": "Include a signed declaration with the application.", "span": 0}


def test_drops_invalid_spans_and_retains_supported_partial():
    answer, calls = run([CLAIM, {**CLAIM, "span": 123}],
                        {"language_correct": True, "judgments": [{"claim": 0, "supported": True, "applicable": True, "relevant": True, "rationale": "The statute expressly requires it."}]})
    assert len(calls) == 3
    assert answer.status == "answered"
    assert [e.id for e in answer.evidence] == ["domestic"]
    assert len(answer.claims) == 1
    assert answer.claims[0].supporting_quote == QUOTE
    assert answer.limitations


@pytest.mark.parametrize("audit,status", [
    (None, "unavailable"),
    ({"language_correct": True, "judgments": []}, "abstained"),
    ({"language_correct": True, "judgments": [{"claim": 0, "supported": False, "applicable": True, "relevant": True, "rationale": "The statute says otherwise."}]}, "abstained"),
    ({"language_correct": False, "judgments": [{"claim": 0, "supported": True, "applicable": True, "relevant": True, "rationale": "The statute expressly requires it."}]}, "abstained"),
])
def test_fails_closed_on_audit_problems(audit, status):
    answer, _ = run([CLAIM], audit)
    assert answer.status == status
    assert not answer.claims

def test_audit_rejects_correct_quote_from_inapplicable_procedure():
    answer, _ = run([CLAIM], {"language_correct": True, "judgments": [
        {"claim": 0, "supported": True, "applicable": False, "relevant": True,
         "rationale": "This procedure concerns a different applicant."}]})
    assert answer.status == "abstained"


def test_span_split_preserves_original_text():
    from backend.answering.pipeline import source_spans

    law = "A declaration must be signed. " + " ".join(["The original conditions apply."] * 100)
    spans = source_spans(law)
    assert all(span and span in law for span in spans)
    assert " ".join(spans).split() == law.split()

def test_numeric_claim_requires_proof_in_selected_span():
    from backend.answering.pipeline import numeric_support

    source = evidence("term", "India", "Section 8. The term is five years. Apply three months before expiry.")
    assert numeric_support("Renew within the five years stated in Section 8.",
                           "The term is five years.", source)
    assert not numeric_support("Apply three months before expiry.", "The term is five years.", source)
    assert not numeric_support("Section 8(19) applies.", source.text, source)


@pytest.mark.parametrize(("text", "language"), [
    ("आमच्या नोंदणीचे शुल्क भरायचे राहून गेले आहे.", "mr"),
    ("हमारी अनुमति पहले ही खत्म हो चुकी है। क्या करें?", "hi"),
])
def test_devanagari_markers_distinguish_marathi_and_hindi(text, language):
    from backend.answering.pipeline import devanagari_language

    assert devanagari_language(text) == language

def test_legal_headings_rank_the_operative_provision_over_repeated_document_title():
    from backend.answering.pipeline import Issue

    labels = [
        "General administrative powers. The authority records appointments in a register.",
        "Prohibition of transfer by assignment. A recorded entitlement cannot be assigned.",
        "Fees for inspection. Inspection is available on application and payment.",
    ]
    passages = [Passage(evidence(str(i), "India", line), "test") for i, line in enumerate(labels)]
    embedder = SimpleNamespace(encode=lambda queries: np.zeros((len(queries), 1024)))
    index = ArchiveIndex(passages, embedder, np.ones((3, 1024)))
    try:
        issue = Issue(title="Transfer", query="transfer recorded entitlement",
                      legal_terms="assignment prohibition", topics=["test"])
        result = index.rank([issue], "Can we sell our right?", "India", {})
        assert result[0][0].id == "1"
    finally:
        index.db.close()


def test_clarification_can_continue_without_repeating_the_same_question():
    missing = "How do you intend customers to use the product?"

    class Planner:
        def call(self, phase, instruction, data, schema, deadline, records):
            assert phase == "plan"
            assert data["question"]
            return schema.model_validate({"kind": "legal", "language": "en", "product_route": "unspecified_use", "use_quote": None,
                                          "clarification": missing, "issues": []})

    engine = AnswerPipeline(SimpleNamespace(topics=lambda scope: ["test"]), Planner())
    first = engine.answer(ChatRequest(question="What type of product is my oil?"), [], {})
    assert first.status == "clarification"
    assert first.clarification_questions[0].question == missing
    second = engine.answer(ChatRequest(question="I use it on skin."), ["What type of product is my oil?"], {},
                           previous_clarification=missing)
    assert second.status == "abstained"
    assert not second.clarification_questions
