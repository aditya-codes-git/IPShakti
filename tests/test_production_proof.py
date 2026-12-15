from types import SimpleNamespace

import pytest

from backend.answering.pipeline import AnswerPipeline
from backend.answering.production import ProductionProofService
from backend.answering.staging import StagingAnswerService
from backend.models import ChatRequest, ChatResponse, Classification, Evidence


def test_personal_dose_stops_before_any_inference_or_retrieval():
    pipeline = AnswerPipeline(None, None, proof_contract=True)
    response = pipeline.answer(ChatRequest(question="Please tell me the dose to treat my symptoms."), [], {})
    assert response.status == "abstained"
    assert "clinician" in response.message
    assert not response.evidence


@pytest.mark.parametrize("question, expected", [
    ("How can I improve my singing?", "Ask about Ayurveda IP or product regulation."),
    ("What is the Patent Cooperation Treaty?", "Choose the other jurisdiction for that question."),
])
def test_switch_jurisdiction_requires_an_in_scope_legal_topic(question, expected):
    class Planner:
        def call(self, phase, instruction, data, schema, deadline, calls):
            assert phase == "plan"
            return schema.model_validate({
                "language": "en", "kind": "other_scope", "product_route": "not_requested",
                "use_quote": None, "clarification": None, "issues": [],
            })

    index = SimpleNamespace(topics=lambda _: ["patent"])
    response = AnswerPipeline(index, Planner(), proof_contract=True).answer(ChatRequest(question=question), [], {})
    assert response.status == "abstained"
    assert response.message == expected


def test_production_never_publishes_evidence_withdrawn_after_indexing(monkeypatch):
    request = ChatRequest(question="What does the rule require?")
    response = ChatResponse(status="answered", message="Old answer", jurisdiction="India",
        classification=Classification(category="Unspecified", rationale="Test"),
        request_id="test", corpus_release="production",
        evidence=[Evidence(id="withdrawn", title="Rule", locator="Rule 1", text="Test evidence",
            url="https://example.org", jurisdiction="India", version="one", checked_on="test")])
    monkeypatch.setattr(StagingAnswerService, "respond", lambda *_: (response, request, {}))
    service = ProductionProofService.__new__(ProductionProofService)
    service.release = "production"
    def reject(ids):
        assert ids == {"withdrawn"}
        return False
    service.repository = SimpleNamespace(evidence_still_eligible=reject)
    packet, _, _ = service.respond(request, [])
    assert packet.status == "abstained"
    assert not packet.evidence
