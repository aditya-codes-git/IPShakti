"""Run the proof pipeline on production-eligible database passages."""
from datetime import datetime, timezone
import json

import numpy as np

from backend.corpus_profiles import PHASE1_LIMITS, PHASE1_RELEASE
from backend.knowledge_models import digest
from backend.models import ChatResponse, Evidence

from .corpus import ArchiveIndex, Passage
from .inference import ProofInference, SUPER_MODEL
from .pipeline import AnswerPipeline
from .staging import StagingAnswerService


class ProductionProofService(StagingAnswerService):
    answer_version = "production_proof_v1"
    pipeline = "answer_proof"
    evidence_notice = None
    knowledge_scope = "production_eligible"

    def __init__(self, settings, repository, legacy):
        self.release = settings.knowledge_channel or settings.corpus_release
        self.repository = repository
        self.legacy = legacy
        rows = repository.proof_corpus()
        if not rows:
            raise RuntimeError("The production corpus has no eligible indexed passages.")
        passages = []
        for row in rows:
            evidence = Evidence.model_validate({**row, "provenance": {"sha256": digest(row["text"])}})
            passages.append(Passage(evidence, row["topic"]))
        vectors = np.asarray([json.loads(row["vector"]) for row in rows], dtype=np.float32)
        signature = digest("\n".join(f"{p.evidence.id}:{p.evidence.provenance['sha256']}" for p in passages))
        index = ArchiveIndex(passages, legacy.embedder, vectors)
        super().__init__(AnswerPipeline(index, ProofInference(settings), proof_contract=True), signature)
        self.source_topics = ({p.evidence.id: p.topic for p in passages}
                              if settings.corpus_release == PHASE1_RELEASE else {})
        self.metadata.pop("pipeline_revision")
        self.metadata.update(planner_model=settings.groq_language_model, draft_model=SUPER_MODEL,
                             audit_model=SUPER_MODEL, audit_standby_model=settings.groq_model)

    def respond(self, request, rows):
        previous = ((rows[0].get("answer") or {}).get("routing") or {}) if rows else {}
        if (request.label is not None or request.input_type == "label" or request.legal_as_of
                or (request.clarification_reply and previous.get("pipeline") != self.pipeline)):
            answer, payload, snapshot = self.legacy.respond(request, rows)
            return answer, payload, snapshot
        answer, payload, snapshot = super().respond(request, rows)
        answer.routing.pop("pipeline_revision", None)
        if answer.evidence and not self.repository.evidence_still_eligible({e.id for e in answer.evidence}):
            answer = ChatResponse(status="abstained", message="The source package changed. Please retry.",
                                  jurisdiction=answer.jurisdiction, classification=answer.classification,
                                  request_id=answer.request_id, corpus_release=self.release, language=answer.language,
                                  routing={"pipeline": self.pipeline})
        if answer.claims:
            for evidence in answer.evidence:
                limit = PHASE1_LIMITS.get(self.source_topics.get(evidence.id))
                if limit and limit not in answer.limitations:
                    answer.limitations.append(limit)
            self.last_successful_answer_at = datetime.now(timezone.utc).isoformat()
        return answer, payload, snapshot

    def chat(self, request):
        if request.label is not None or request.input_type == "label":
            return self.legacy.chat(request)
        return super().chat(request)
