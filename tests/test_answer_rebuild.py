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
                {"anchor": "how is it signed?", "title": "Declaration", "query": "signed declaration application", "topics": ["test"]}]})
        if phase == "draft":
            return schema.model_validate({"claims": self.draft})
        if self.audit is None:
            raise InferenceUnavailable("audit")
        return schema.model_validate(self.audit)


def run(draft, audit, extra_passages=()):
    embedder = SimpleNamespace(encode=lambda queries: np.ones((len(queries), 1024)))
    passages = [Passage(evidence("domestic", "India", QUOTE), "test"),
                Passage(evidence("international", "International", QUOTE), "test"), *extra_passages]
    index = ArchiveIndex(passages, embedder, np.ones((len(passages), 1024)))
    model = Model(draft, audit)
    try:
        answer = AnswerPipeline(index, model).answer(ChatRequest(question="And how is it signed?"),
                                                      ["I am filing an application."], {})
    finally:
        index.db.close()
    assert valid_packet(answer.model_dump(), "India")
    assert model.calls[0][1]["prior_user_messages_in_order"] == ["I am filing an application."]
    return answer, model.calls


CLAIM = {"issue": 0, "text": "Include a signed declaration with the application.",
         "references": [{"source": 0, "span": 0}]}


def verdict(status="supported", index=0):
    return {"claim": index, "verdict": status}


def audit(*judgments, language_correct=True, conflicts=()):
    return {"language_correct": language_correct, "judgments": list(judgments), "conflicts": list(conflicts)}


def test_drops_invalid_spans_and_retains_supported_partial():
    answer, calls = run([CLAIM, {**CLAIM, "references": [{"source": 0, "span": 123}]}],
                        audit(verdict()))
    assert len(calls) == 3
    assert answer.status == "answered"
    assert [e.id for e in answer.evidence] == ["domestic"]
    assert len(answer.claims) == 1
    assert answer.claims[0].supporting_quote == QUOTE
    assert answer.limitations


@pytest.mark.parametrize("audit,status", [
    (None, "unavailable"),
    (audit(), "abstained"),
    (audit(verdict("unsupported")), "abstained"),
    (audit(verdict(), language_correct=False), "abstained"),
])
def test_fails_closed_on_audit_problems(audit, status):
    answer, _ = run([CLAIM], audit)
    assert answer.status == status
    assert not answer.claims

def test_audit_rejects_correct_quote_from_inapplicable_procedure():
    answer, _ = run([CLAIM], audit(verdict("inapplicable")))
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
        issue = Issue(anchor="sell our right", title="Transfer", query="transfer recorded entitlement",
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

def test_planner_anchors_reject_unrequested_issues_and_keep_distinct_requests():
    from backend.answering.pipeline import Issue, scoped_issues

    name = Issue(anchor="Can I register the mark", title="Registration", query="register a mark",
                 topics=["trademark", "unknown"])
    permission = Issue(anchor="when may I import it?", title="Import", query="import regulation", topics=["food"])
    speculative = Issue(anchor="Should I screen biodiversity obligations", title="Benefit sharing",
                        query="biodiversity obligations", topics=["biodiversity"])
    duplicate = Issue(anchor="register the mark", title="Another search", query="mark filing", topics=["trademark"])
    result = scoped_issues([name, speculative, duplicate, permission],
        "Can I register the mark, and when may I import it?", ["trademark", "food", "biodiversity"])
    assert [i.title for i in result] == ["Registration", "Import"]
    assert result[0].topics == ["trademark"]


def test_linked_passages_survive_lower_ranked_material_without_crossing_editions():
    from backend.answering.pipeline import select_evidence

    rule = evidence("rule", "India", "Section 1. See section 4 and the Schedule for the scope of the requirement.")
    definition = evidence("definition", "India", "General definitions of the regulated procedure.").model_copy(
        update={"locator": "Section 4 · page 9"})
    schedule = evidence("schedule", "India", "Description of entries covered by the requirement.").model_copy(
        update={"locator": "Schedule"})
    old = definition.model_copy(update={"id": "old", "version": "superseded"})
    other = definition.model_copy(update={"id": "other", "url": "https://example.org/other"})
    noise = [evidence(str(i), "India", ("Unrelated provisions and material. " * 18) + str(i)) for i in range(4)]
    passages = [Passage(e, "test") for e in [rule, definition, schedule, old, other, *noise]]
    index = ArchiveIndex(passages, None, np.ones((len(passages), 1024)))
    try:
        assert {e.id for e in index.connected(rule)} == {"definition", "schedule"}
        sources, membership = select_evidence([[rule, *noise]], limit=1100, related=index.connected)
        ids = [e.id for e in sources]
        assert ids[0] == "rule"
        assert {"definition", "schedule"} <= set(ids)
        assert {ids[i] for i in membership[0]} == set(ids)
    finally:
        index.db.close()


def test_multiple_exact_references_reach_one_audit_and_survive_packet_validation():
    rule = evidence("requirement", "India", "The filing is due within six months of publication.")
    exception = evidence("exception", "India", "An applicant with an extension may file within nine months.").model_copy(
        update={"locator": "Section 2"})
    index = SimpleNamespace(topics=lambda scope: ["test"], connected=lambda source: (),
                            rank=lambda issues, question, scope, trace: [[rule, exception]])
    claim = {"issue": 0, "text": "File within six months of publication, or nine months with an extension.",
             "references": [{"source": 0, "span": 0}, {"source": 1, "span": 0}]}
    model = Model([claim], audit(verdict()))
    response = AnswerPipeline(index, model).answer(ChatRequest(question="And how is it signed?"), [], {})
    assert [phase for phase, _ in model.calls] == ["plan", "draft", "audit"]
    assert model.calls[-1][1]["claims"][0]["references"] == claim["references"]
    packet = response.model_dump()
    assert packet["claims"][0]["citation_spans"] == {"requirement": [rule.text], "exception": [exception.text]}
    assert response.coverage[0].evidence_ids == ["requirement", "exception"]
    assert valid_packet(packet, "India")
    packet["claims"][0]["citation_spans"]["exception"] = [rule.text]
    assert not valid_packet(packet, "India")


@pytest.mark.parametrize(("retain", "remaining"), [(None, 1), (0, 2)])
def test_answer_wide_conflicts_do_not_remove_independently_supported_claims(retain, remaining):
    from backend.answering.pipeline import Audit, audit_decisions

    result = audit_decisions(Audit.model_validate(audit(
        verdict(index=0), verdict(index=1), verdict(index=2),
        conflicts=[{"claims": [0, 1], "retain": retain}])
    ), {0, 1, 2})
    assert result[2] == "supported"
    assert result[1] == "contradicted"
    assert sum(v == "supported" for v in result.values()) == remaining


def test_missing_governing_material_is_not_reported_as_missing_user_facts():
    unsupported, _ = run([CLAIM], audit(verdict("missing_evidence")))
    factual, _ = run([CLAIM], audit(verdict("missing_user_fact")))
    assert unsupported.coverage[0].status == "coverage_gap"
    assert factual.coverage[0].status == "needs_information"
    assert not unsupported.clarification_questions


def test_old_packet_keeps_legacy_citation_contract():
    from backend.models import VerifiedClaim

    claim = VerifiedClaim(text="The declaration must be signed.", evidence_ids=["old"], supporting_quote=QUOTE)
    assert "citation_spans" not in claim.model_dump()
    packet = {"status": "answered", "jurisdiction": "India", "claims": [claim.model_dump()],
              "evidence": [evidence("old", "India", QUOTE).model_dump()]}
    assert valid_packet(packet, "India")
    packet["claims"][0]["evidence_ids"].append("missing")
    assert not valid_packet(packet, "India")

def test_whole_answer_conflict_withholds_conflicting_claims_from_packet():
    denied = {**CLAIM, "text": "A signed declaration is optional."}
    separate = {**CLAIM, "text": "Provide the declaration with the filing."}
    answer, _ = run([CLAIM, denied, separate], audit(
        verdict(index=0), verdict(index=1), verdict(index=2),
        conflicts=[{"claims": [0, 1], "retain": None}]))
    assert [claim.text for claim in answer.claims] == [separate["text"]]
    assert answer.coverage[0].status == "partial"


def test_missing_law_does_not_turn_into_a_clarification():
    class ClarifyingPlanner(Model):
        def call(self, phase, instruction, data, schema, deadline, records):
            response = super().call(phase, instruction, data, schema, deadline, records)
            if phase == "plan":
                return response.model_copy(update={"clarification": "When did you file?"})
            return response

    source = evidence("domestic", "India", QUOTE)
    index = SimpleNamespace(topics=lambda scope: ["test"], connected=lambda item: (),
                            rank=lambda issues, question, scope, trace: [[source]])
    model = ClarifyingPlanner([CLAIM], audit(verdict("missing_evidence")))
    answer = AnswerPipeline(index, model).answer(ChatRequest(question="And how is it signed?"), [], {})
    assert answer.status == "abstained"
    assert not answer.clarification_questions
    assert answer.coverage[0].status == "coverage_gap"


def test_deadline_with_same_number_but_different_unit_fails_exact_check():
    from backend.answering.pipeline import numeric_support

    source = evidence("date", "India", "Notice must be provided within three days after the event.")
    assert numeric_support("Send notice within 3 days.", source.text, source)
    assert not numeric_support("Send notice within three months.", source.text, source)

def test_split_provision_keeps_companion_excerpt_when_budget_allows():
    from backend.answering.pipeline import select_evidence

    head = evidence("head", "India", "A registered holder may request a copy.").model_copy(
        update={"locator": "Section 1 · PDF pages 1–2 · excerpt 1/2"})
    tail = evidence("tail", "India", "Provided that the holder must identify the requested filing.").model_copy(
        update={"locator": "Section 1 · PDF pages 1–2 · excerpt 2/2"})
    index = ArchiveIndex([Passage(head, "test"), Passage(tail, "test")], None, np.ones((2, 1024)))
    try:
        sources, membership = select_evidence([[head]], related=index.connected)
        assert [e.id for e in sources] == ["head", "tail"]
        assert membership == [[0, 1]]
    finally:
        index.db.close()
