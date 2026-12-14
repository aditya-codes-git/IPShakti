"""Serve the frozen, unreviewed development snapshot only in isolated staging."""
from collections import Counter
from datetime import datetime, timezone
import json

from fastapi import HTTPException
import numpy as np

from backend.config import ROOT, STAGING_DEVELOPMENT_RELEASE
from backend.conversation_context import CONTEXT_VERSION
from backend.embeddings import CF_MODEL, CF_REVISION, create_embedder
from backend.knowledge_models import identity
from backend.models import Evidence
from backend.telemetry import current_trace

from .corpus import ArchiveIndex, Passage, WARNING
from .inference import Inference
from .pipeline import AnswerPipeline

CORPUS = ROOT / "deployment" / "staging-answer-rebuild.npz"
PIPELINE_REVISION = "0fd2928c71f729f639a052bfee02fcb2ec2285b9"
PIPELINE = "answer_rebuild"


def source_document_id(passage):
    e = passage.evidence
    return identity(e.url, e.version, e.jurisdiction, passage.topic)


class StagingAnswerService:
    answer_version = "answer_rebuild_0fd2928"

    def __init__(self, engine, digest):
        self.engine = engine
        self.embedder = engine.index.embedder
        self.last_successful_answer_at = None
        counts = Counter(p.topic for p in engine.index.passages)
        self.metadata = {"answer_pipeline": PIPELINE, "pipeline_revision": PIPELINE_REVISION,
                         "answer_corpus_release": STAGING_DEVELOPMENT_RELEASE,
                         "indexed_passages": sum(counts.values()), "domain_count": len(counts),
                         "passages_by_domain": dict(sorted(counts.items())),
                         "corpus_sha256": digest, "evidence_scope": "unverified_development"}

    @classmethod
    def load(cls, settings):
        from backend.knowledge_models import digest

        if settings.app_env != "staging" or not settings.staging_answer_rebuild:
            raise ValueError("A staging-only opt-in is required for development evidence.")
        if settings.embedding_backend != "cloudflare":
            raise ValueError("The development snapshot requires the existing Cloudflare embedding profile.")
        if not (settings.nvidia_api_key and settings.cloudflare_account_id and settings.cloudflare_api_token):
            raise ValueError("Staging requires the configured inference and embedding providers.")
        with np.load(CORPUS, allow_pickle=False) as data:
            catalog = json.loads(data["catalog"].tobytes())
            if (catalog["embedding_model"], catalog["embedding_revision"]) != (CF_MODEL, CF_REVISION):
                raise ValueError("The snapshot embedding profile does not match the query embedder.")
            passages = [Passage(Evidence.model_validate(row["evidence"]), row["topic"])
                        for row in catalog["passages"]]
            if (len(passages) != 1524 or len({p.topic for p in passages}) != 23
                    or any(p.evidence.review_status != "unverified"
                           or p.evidence.provenance.get("dates_verified") is not False for p in passages)):
                raise ValueError("The isolated development snapshot failed its scope check.")
            index = ArchiveIndex(passages, create_embedder(settings), data["vectors"])
        return cls(AnswerPipeline(index, Inference(settings)), digest(CORPUS.read_bytes()))

    def close(self):
        self.engine.inference.close()
        self.engine.index.db.close()

    def sources(self):
        items = {}
        for p in self.engine.index.passages:
            e = p.evidence
            key = source_document_id(p)
            item = items.setdefault(key, {"id": key, "title": e.title, "url": e.url, "version": e.version,
                                          "authority": e.provenance["publisher"], "topic": p.topic,
                                          "jurisdiction": e.jurisdiction, "review_status": "unverified",
                                          "indexed_passages": 0})
            item["indexed_passages"] += 1
        return {**self.metadata, "release": STAGING_DEVELOPMENT_RELEASE,
                "coverage": WARNING, "sources": list(items.values())}

    def source_passages(self, source_id):
        passages = [p.evidence for p in self.engine.index.passages if source_document_id(p) == source_id]
        return sorted(passages, key=lambda evidence: evidence.locator)[:200]

    def chat(self, request):
        return self.respond(request, [])[0]

    def respond(self, request, rows):
        recent = []
        for row in rows[:4]:
            if (row["jurisdiction"] != request.jurisdiction or row["legal_as_of"] != request.legal_as_of
                    or row["input_type"] == "label"):
                break
            recent.append(row)
        previous = (recent[0].get("answer") or {}) if recent else {}
        pending = (previous.get("clarification_questions") or [None])[0] if (
            previous.get("corpus_release") == STAGING_DEVELOPMENT_RELEASE) else None
        root = None
        if reply := request.clarification_reply:
            if (not recent or reply.turn_id != recent[0]["id"] or not pending
                    or [item.question_id for item in reply.answers] != [pending["id"]]):
                raise HTTPException(409, "That clarification is no longer current. Type your reply in the chat.")
            root = str(reply.turn_id)
            request = request.model_copy(update={"question": reply.answers[0].answer})
        diagnostics = {}
        answer = self.engine.answer(request, [r["question"] for r in reversed(recent)], diagnostics,
                                    previous_clarification=pending["question"] if pending else None)
        answer.corpus_release = STAGING_DEVELOPMENT_RELEASE
        answer.routing.update(pipeline=PIPELINE, pipeline_revision=PIPELINE_REVISION)
        answer.retrieval.update(knowledge_scope="unverified_development")
        answer.limitations.append(WARNING)
        if answer.claims:
            answer.evidence_status = "Unverified development evidence"
            self.last_successful_answer_at = datetime.now(timezone.utc).isoformat()
        trace = current_trace.get()
        if trace is not None:
            trace.context.update(answer_pipeline=PIPELINE, knowledge_scope="unverified_development")
            for call in diagnostics.get("calls", []):
                trace.providers.append({**{key: call[key] for key in ("provider", "model", "phase", "http", "seconds",
                                                                       "error", "quota") if key in call},
                                        "input_tokens": call.get("usage", {}).get("prompt_tokens"),
                                        "output_tokens": call.get("usage", {}).get("completion_tokens")})
        snapshot = {"version": CONTEXT_VERSION, "answer_version": self.answer_version,
                    "facts": request.facts.model_dump(), "fact_provenance": {},
                    "source_turn_ids": [str(row["id"]) for row in recent],
                    "root_turn_id": root, "source_release": STAGING_DEVELOPMENT_RELEASE,
                    "intent": "followup" if root else "independent_question",
                    "resolution": "resolved" if root else "standalone"}
        return answer, request, snapshot
