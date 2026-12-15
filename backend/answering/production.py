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
from .staging import StagingAnswerService, load_public_archive


ARCHIVE_RELEASE = "public-archive-2026-12-13-v1"
ARCHIVE_NOTICE = "Includes dated public-source snapshots. Check the cited version and any later changes before acting."


class ProductionProofService(StagingAnswerService):
    answer_version = "production_proof_v1"
    pipeline = "answer_proof"
    evidence_notice = None
    knowledge_scope = "production_eligible"
    archive_ids = frozenset()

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
        self.archive_ids = frozenset()
        if settings.production_public_archive:
            archive, archive_vectors = load_public_archive()
            known = {(p.topic, p.evidence.jurisdiction, p.evidence.url, p.evidence.text) for p in passages}
            extra = [i for i, p in enumerate(archive)
                     if (p.topic, p.evidence.jurisdiction, p.evidence.url, p.evidence.text) not in known]
            passages.extend(archive[i] for i in extra)
            vectors = np.concatenate((vectors, archive_vectors[extra]))
            self.archive_ids = frozenset(archive[i].evidence.id for i in extra)
            self.release = ARCHIVE_RELEASE
            self.knowledge_scope = "production_with_public_archive"
        signature = digest("\n".join(f"{p.evidence.id}:{p.evidence.provenance['sha256']}" for p in passages))
        index = ArchiveIndex(passages, legacy.embedder, vectors)
        super().__init__(AnswerPipeline(index, ProofInference(settings), proof_contract=True), signature)
        self.source_topics = ({p.evidence.id: p.topic for p in passages}
                              if settings.corpus_release == PHASE1_RELEASE else {})
        self.metadata.pop("pipeline_revision")
        self.metadata.update(planner_model=settings.groq_language_model, draft_model=SUPER_MODEL,
                             audit_model=SUPER_MODEL, audit_standby_model=settings.groq_model,
                             public_archive_passages=len(self.archive_ids))

    def sources(self):
        return {**super().sources(), "coverage": ARCHIVE_NOTICE}

    def source_passages(self, source_id):
        passages = super().source_passages(source_id)
        database_ids = {e.id for e in passages} - self.archive_ids
        if database_ids and not self.repository.evidence_still_eligible(database_ids):
            return [e for e in passages if e.id in self.archive_ids]
        return passages

    def evidence_still_available(self, ids, legal_as_of=None, **kwargs):
        ids = set(ids)
        database_ids = ids if legal_as_of else ids - self.archive_ids
        if not database_ids:
            return bool(ids)
        if legal_as_of is not None or kwargs:
            return self.repository.evidence_still_eligible(database_ids, legal_as_of, **kwargs)
        return self.repository.evidence_still_eligible(database_ids)

    def respond(self, request, rows):
        previous = ((rows[0].get("answer") or {}).get("routing") or {}) if rows else {}
        if (request.label is not None or request.input_type == "label" or request.legal_as_of
                or (request.clarification_reply and previous.get("pipeline") != self.pipeline)):
            answer, payload, snapshot = self.legacy.respond(request, rows)
            return answer, payload, snapshot
        answer, payload, snapshot = super().respond(request, rows)
        answer.routing.pop("pipeline_revision", None)
        archive_used = any(e.id in self.archive_ids for e in answer.evidence)
        if answer.evidence and not self.evidence_still_available({e.id for e in answer.evidence}):
            answer = ChatResponse(status="abstained", message="The source package changed. Please retry.",
                                  jurisdiction=answer.jurisdiction, classification=answer.classification,
                                  request_id=answer.request_id, corpus_release=self.release, language=answer.language,
                                  routing={"pipeline": self.pipeline})
        if answer.claims:
            if archive_used:
                answer.evidence_status = "Public archive evidence"
                answer.limitations.append(ARCHIVE_NOTICE)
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
