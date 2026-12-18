from fastapi.testclient import TestClient
from uuid import uuid4
import pytest
from pydantic import ValidationError

from backend import main
from backend.answering.staging import PIPELINE_REVISION
from backend.config import Settings
from backend.corpus_profiles import PHASE1_RELEASE
from backend.embeddings import CF_MODEL, CF_REVISION


def test_development_pipeline_cannot_start_in_production():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production", staging_answer_rebuild=True)


def test_staging_serves_frozen_development_index_without_inference(monkeypatch):
    settings = Settings(
        _env_file=None, app_env="staging", staging_project_ref="syntheticstage",
        database_url="postgresql://postgres:fake@db.syntheticstage.supabase.co/postgres",
        supabase_url="https://syntheticstage.supabase.co", staging_require_access_code=False,
        staging_answer_rebuild=True, embedding_backend="cloudflare", embedding_model=CF_MODEL,
        embedding_revision=CF_REVISION, corpus_release=PHASE1_RELEASE,
        nvidia_api_key="synthetic", cloudflare_account_id="synthetic", cloudflare_api_token="synthetic",
    )
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    monkeypatch.setattr(main.Repository, "pool", property(lambda self: None))
    app = main.create_app()
    with TestClient(app) as client:
        metadata = client.get("/api/health").json()
        assert metadata["answer_pipeline"] == "answer_rebuild"
        assert metadata["pipeline_revision"] == PIPELINE_REVISION
        assert metadata["indexed_passages"] == 1524
        assert metadata["domain_count"] == 23
        assert metadata["passages_by_domain"]["trademark"] > 0
        source_data = client.get("/api/sources").json()
        assert source_data["evidence_scope"] == "unverified_development"
        assert sum(s["indexed_passages"] for s in source_data["sources"]) == 1524
        assert {s["review_status"] for s in source_data["sources"]} == {"unverified"}
        doc = next(s for s in source_data["sources"] if s["topic"] == "trademark")
        url = "/api/research/sources/" + doc["id"]
        assert client.get(url).status_code == 401
        app.dependency_overrides[main.require_user] = lambda: main.AuthUser(id=uuid4())
        passages = client.get(url).json()["passages"]
        assert len(passages) == min(200, doc["indexed_passages"])
        assert all(p["review_status"] == "unverified" and p["url"] == doc["url"] for p in passages)
        assert client.get("/api/research/sources/unknown").json() == {"passages": []}
        app.dependency_overrides.clear()
        readiness = client.get("/api/readiness").json()
        assert readiness["indexed_chunks"] == 1524
        assert not readiness["generation_live_tested"]
        response = client.post("/api/chat", json={"question": "Synthetic staging probe"})
        assert response.status_code == 401

def test_saved_context_survives_reload_and_preserves_grounding():
    from uuid import uuid4
    from types import SimpleNamespace
    from backend.answering.pipeline import AnswerPipeline
    from backend.answering.staging import StagingAnswerService
    from backend.conversation_context import finalize_snapshot, history_notices
    from backend.conversations import SavedTurnRequest

    class Stub:
        def __init__(self):
            self.plans = []
            self.drafts = []

        def call(self, phase, instruction, packet, schema, deadline, calls):
            if phase == "plan":
                self.plans.append(packet)
                question = packet["question"]
                reply = question == "A third party will make it."
                correction = question.startswith("Actually,")
                different = question.startswith("I have a different")
                statements = []
                if question.startswith("I sell"):
                    statements = [{"field": "intended_use", "quote": "on intact skin", "kind": "explicit"},
                                  {"field": "label_claims", "quote": "moisturises", "kind": "explicit"}]
                if reply:
                    statements = [{"field": "manufacturing", "quote": question, "kind": "explicit"}]
                if correction:
                    statements = [{"field": "label_claims", "quote": "treats eczema", "kind": "explicit"}]
                if question.startswith("What if"):
                    statements = [{"field": "manufacturing", "quote": "I make it myself", "kind": "explicit"}]
                return schema.model_validate({"kind": "legal", "language": "en", "product_route": "not_requested",
                    "use_quote": None, "clarification": "Who will make the oil?" if question.startswith("I sell") else None,
                    "clarification_target": "manufacturing" if question.startswith("I sell") else None,
                    "continuity": "new_subject" if different else "answers_clarification" if reply else "same_subject",
                    "user_statements": statements,
                    "issues": [{"anchor": question, "title": "Manufacture", "query": "cosmetic manufacturer", "topics": []}]})
            if phase == "draft":
                self.drafts.append(packet)
                return schema.model_validate({"claims": [{"issue": 0, "text": "Manufacturers must register before sale.",
                                                         "references": [{"source": 0, "span": 0}]}]})
            return schema.model_validate({"language_correct": True, "judgments": [{"claim": 0, "verdict": "supported"}],
                                          "conflicts": []})

    from backend.models import Evidence
    e = Evidence(id="sample", title="Fixture", locator="Rule 1", text="Manufacturers must register before sale.",
                 url="https://example.test", jurisdiction="India", version="fixture", checked_on="unverified")
    stub = Stub()
    index = SimpleNamespace(embedder=None, passages=[], topics=lambda _: [], rank=lambda *a: [[e]], connected=lambda _: [])
    engine = AnswerPipeline(index, stub)
    rows = []

    def send(question, reply=None):
        request = SavedTurnRequest(id=uuid4(), question=question, clarification_reply=reply)
        # Reconstruct the adapter between turns. Only the saved rows carry context.
        answer, request_used, snapshot = StagingAnswerService(engine, "fixture").respond(request, rows)
        finalize_snapshot(snapshot, answer, request_used.question)
        answer.context = snapshot
        rows.insert(0, {"id": request.id, "question": question, "jurisdiction": "India",
                        "legal_as_of": None, "input_type": "text", "facts": request.facts.model_dump(),
                        "input_context": {"clarification_reply": reply} if reply else None,
                        "answer": answer.model_dump(mode="json")})
        return answer

    first = send("I sell oil for massage on intact skin. My label says it moisturises.")
    assert first.status == "answered"
    assert first.clarification_questions[0].question == "Who will make the oil?"
    assert first.context["user_statements"]["intended_use"]["turn_id"] == str(rows[0]["id"])
    second = send("Product details supplied", {"turn_id": rows[0]["id"],
        "answers": [{"question_id": first.clarification_questions[0].id, "answer": "A third party will make it."}]})
    assert stub.plans[-1]["question"] == "A third party will make it."
    assert stub.plans[-1]["previous_clarification"] == "Who will make the oil?"
    assert stub.plans[-1]['recent_dialogue_for_reference_only'][0]['user_question'] == rows[1]['question']
    assert stub.drafts[-1]['recent_dialogue_for_reference_only'][0]['assistant_status'] == first.status
    assert second.context["product_id"] == first.context["product_id"]
    assert second.context["user_statements"]["manufacturing"]["quote"] == "A third party will make it."
    assert not second.clarification_questions
    imagined = send("What if I make it myself?")
    assert imagined.context["user_statements"]["manufacturing"]["quote"] == "A third party will make it."
    for _ in range(4):
        send("What about the permit?")
    assert all("on intact skin" not in text for text in stub.plans[-1]["prior_user_messages_in_order"])
    assert "on intact skin" in stub.drafts[-1]["confirmed_user_statements"]["intended_use"]
    corrected = send("Actually, my label now says it treats eczema.")
    assert "eczema" in corrected.context["user_statements"]["label_claims"]["quote"]
    history_notices(list(reversed(rows)), "archive-development")
    assert "Product facts changed" in rows[-1]["context_notice"]
    fresh = send("I have a different product. What licence is needed?")
    assert fresh.context["product_id"] != first.context["product_id"]
    assert fresh.context["user_statements"] == {}
    assert stub.drafts[-1]["prior_user_messages_in_order"] == []
    assert 'recent_dialogue_for_reference_only' not in stub.drafts[-1]
    assert len(stub.plans) == len(stub.drafts) == len(rows)


@pytest.mark.parametrize(("text", "quote", "kind", "direct"), [
    ("I might use it as food.", "use it as food", "explicit", False),
    ("I think it is a food.", "it is a food", "explicit", False),
    ("I sell oil. Suppose I use it as food.", "I use it as food", "explicit", False),
    ("Could I sell it as food?", "sell it as food", "explicit", False),
    ("I sell it for massage.", "as a drug", "explicit", False),
    ("I use it on skin.", "I use it on skin", "inferred", False),
    ("Not sure", "Not sure", "explicit", True),
])
def test_only_literal_unqualified_user_statements_are_persisted(text, quote, kind, direct):
    from backend.answering.context import UserStatement, explicit_statement
    assert explicit_statement(text, UserStatement(field="intended_use", quote=quote, kind=kind),
                              direct_reply=direct) is None

def test_explicit_fields_survive_a_planner_that_omits_fact_proposals():
    from types import SimpleNamespace
    from uuid import uuid4
    from backend.answering.context import ConversationContext
    from backend.conversations import SavedTurnRequest

    request = SavedTurnRequest(id=uuid4(), question="We sell pear extract for culinary use. Our label says it flavours desserts.")
    session = ConversationContext(request, {}, None, False)
    session.apply(SimpleNamespace(kind="legal", continuity="new_subject", user_statements=[]))
    assert session.statements["intended_use"]["quote"] == "We sell pear extract for culinary use."
    assert session.statements["label_claims"]["quote"] == "Our label says it flavours desserts."
    scenario = request.model_copy(update={"question": "Suppose we sell pear extract for culinary use."})
    session = ConversationContext(scenario, {}, None, False)
    session.apply(SimpleNamespace(kind="legal", continuity="new_subject", user_statements=[]))
    assert session.statements == {}

def test_multiclause_product_declarations_keep_each_field_and_multiple_spans():
    from types import SimpleNamespace
    from backend.answering.context import ConversationContext
    from backend.models import ChatRequest

    text = ("We market a plant-based bar under the brand name Pebble. "
            "It is designed to clean hands, and we will manufacture it ourselves. "
            "Our label says it cleans skin and our label says it rinses easily. "
            "Could you explain the licensing route?")
    context = ConversationContext(ChatRequest(question=text), {}, None, False)
    facts = context.apply(SimpleNamespace(kind="legal", continuity="new_subject", user_statements=[]))
    assert context.statements["brand"]["quote"] == "We market a plant-based bar under the brand name Pebble."
    assert context.statements["intended_use"]["quote"] == "It is designed to clean hands"
    assert context.statements["manufacturing"]["quote"] == "we will manufacture it ourselves."
    assert context.statements["label_claims"]["quotes"] == [
        "Our label says it cleans skin", "our label says it rinses easily."]
    assert context.knows("intended_use") and facts.intended_use == "unknown"


@pytest.mark.parametrize(("target", "prompt", "expected"), [
    ("intended_use", "How do customers plan to use it?", None),
    ("manufacturing", "Who will make it?", None),
    ("label_claims", "What exact wording will appear on the label?", "What exact wording will appear on the label?"),
    (None, "Which legal category is it?", None),
])
def test_clarification_requires_a_missing_target_even_when_category_is_unknown(target, prompt, expected):
    from types import SimpleNamespace
    from backend.answering.pipeline import AnswerPipeline
    from backend.answering.staging import StagingAnswerService
    from backend.models import ChatRequest

    text = "The cream is meant to moisturise hands, and I will outsource manufacture. What licensing route should I check?"

    class Planner:
        def call(self, phase, instruction, data, schema, deadline, calls):
            assert phase == "plan"
            assert {"intended_use", "manufacturing"} <= data["explicit_current_statements"].keys()
            return schema.model_validate({"kind": "legal", "language": "en", "product_route": "unspecified_use",
                "use_quote": None, "clarification": prompt, "clarification_target": target, "issues": [],
                "continuity": "new_subject", "user_statements": []})

    index = SimpleNamespace(embedder=None, passages=[], topics=lambda _: ["cosmetics"])
    answer = StagingAnswerService(AnswerPipeline(index, Planner()), "fixture").chat(ChatRequest(question=text))
    assert answer.facts_used.intended_use == "unknown"
    assert [q.question for q in answer.clarification_questions] == ([expected] if expected else [])
    assert answer.status == ("clarification" if expected else "abstained")


def test_uncertainty_in_question_does_not_discard_preceding_declarations():
    from backend.answering.context import explicit_statement, stated_proposals

    message = "It is meant to clean glass, and I will manufacture it myself. Could it be a regulated product?"
    facts = {p.field: explicit_statement(message, p) for p in stated_proposals(message)}
    assert facts == {"intended_use": "It is meant to clean glass", "manufacturing": "I will manufacture it myself."}
    conditional = "If it were intended to clean glass, I will manufacture it myself."
    assert not list(stated_proposals(conditional))

def test_shared_manufacturing_subject_and_quoted_label_are_preserved():
    from backend.answering.context import explicit_statement, stated_proposals

    text = 'We make this balm for external use and will manufacture it ourselves. Our label says "Unscented".'
    fields = {p.field: explicit_statement(text, p) for p in stated_proposals(text)}
    assert fields["manufacturing"] == "We make this balm for external use and will manufacture it ourselves."
    assert fields["label_claims"] == 'Our label says "Unscented".'
