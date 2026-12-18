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
from backend.models import Evidence, ProductFacts
from backend.telemetry import current_trace

from .corpus import ArchiveIndex, Passage, WARNING
from .context import ConversationContext, recent_dialogue
from .inference import Inference
from .pipeline import AnswerPipeline

CORPUS = ROOT / "deployment" / "staging-answer-rebuild.npz"
PIPELINE_REVISION = "0fd2928c71f729f639a052bfee02fcb2ec2285b9"
PIPELINE = "answer_rebuild"


def load_public_archive():
    with np.load(CORPUS, allow_pickle=False) as data:
        catalog = json.loads(data["catalog"].tobytes())
        if (catalog["embedding_model"], catalog["embedding_revision"]) != (CF_MODEL, CF_REVISION):
            raise ValueError("The snapshot embedding profile does not match the query embedder.")
        passages = [Passage(Evidence.model_validate(row["evidence"]), row["topic"])
                    for row in catalog["passages"]]
        if (len(passages) != 1524 or len({p.topic for p in passages}) != 23
                or any(p.evidence.review_status != "unverified"
                       or p.evidence.provenance.get("dates_verified") is not False for p in passages)):
            raise ValueError("The frozen public archive failed its scope check.")
        return passages, data["vectors"]


def source_document_id(passage):
    e = passage.evidence
    return identity(e.url, e.version, e.jurisdiction, passage.topic)


class StagingAnswerService:
    answer_version = "answer_rebuild_context_v1"
    release = STAGING_DEVELOPMENT_RELEASE
    pipeline = PIPELINE
    knowledge_scope = "unverified_development"
    evidence_notice = WARNING

    def __init__(self, engine, digest):
        self.engine = engine
        self.embedder = engine.index.embedder
        self.last_successful_answer_at = None
        counts = Counter(p.topic for p in engine.index.passages)
        self.metadata = {"answer_pipeline": self.pipeline, "pipeline_revision": PIPELINE_REVISION,
                         "answer_corpus_release": self.release,
                         "indexed_passages": sum(counts.values()), "domain_count": len(counts),
                         "passages_by_domain": dict(sorted(counts.items())),
                         "corpus_sha256": digest, "evidence_scope": self.knowledge_scope}

    @classmethod
    def load(cls, settings):
        from backend.knowledge_models import digest

        if settings.app_env != "staging" or not settings.staging_answer_rebuild:
            raise ValueError("A staging-only opt-in is required for development evidence.")
        if settings.embedding_backend != "cloudflare":
            raise ValueError("The development snapshot requires the existing Cloudflare embedding profile.")
        if not (settings.nvidia_api_key and settings.cloudflare_account_id and settings.cloudflare_api_token):
            raise ValueError("Staging requires the configured inference and embedding providers.")
        passages, vectors = load_public_archive()
        index = ArchiveIndex(passages, create_embedder(settings), vectors)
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
                                          "authority": e.provenance.get("publisher", e.title.split(" · ")[0]),
                                          "topic": p.topic, "checked_on": e.checked_on,
                                          "jurisdiction": e.jurisdiction, "review_status": e.review_status,
                                          "indexed_passages": 0})
            item["indexed_passages"] += 1
        return {**self.metadata, "release": self.release,
                "coverage": self.evidence_notice, "sources": list(items.values())}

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
            previous.get("corpus_release") == self.release) else None
        root = None
        if reply := request.clarification_reply:
            if (not recent or reply.turn_id != recent[0]["id"] or not pending
                    or [item.question_id for item in reply.answers] != [pending["id"]]):
                raise HTTPException(409, "That clarification is no longer current. Type your reply in the chat.")
            root = str(reply.turn_id)
            request = request.model_copy(update={"question": reply.answers[0].answer})
        diagnostics = {}
        saved = previous.get("context") or {}
        if recent and pending and not saved.get("product_id"):
            saved = {"product_id": str(recent[0]["id"])}
        conversation = ConversationContext(request, saved, pending, root is not None)
        conversation.dialogue = recent_dialogue(recent)
        history = []
        for row in reversed(recent):
            context = row.get("input_context") or {}
            reply = context.get("clarification_reply")
            history.append(reply["answers"][0]["answer"] if reply and reply.get("answers") else row["question"])
        answer = self.engine.answer(request, history, diagnostics,
                                    previous_clarification=pending["question"] if pending else None,
                                    conversation=conversation)
        if conversation.same and root is None:
            root = conversation.product_id
        answer.facts_used = ProductFacts.model_validate(conversation.facts)
        answer.corpus_release = self.release
        answer.routing.update(pipeline=self.pipeline, pipeline_revision=PIPELINE_REVISION)
        answer.retrieval.update(knowledge_scope=self.knowledge_scope)
        if self.evidence_notice:
            answer.limitations.append(self.evidence_notice)
        if answer.claims:
            answer.evidence_status = ("Unverified development evidence" if self.evidence_notice
                                      else "Production-eligible evidence")
            if self.evidence_notice:
                self.last_successful_answer_at = datetime.now(timezone.utc).isoformat()
        trace = current_trace.get()
        if trace is not None:
            trace.context.update(answer_pipeline=self.pipeline, knowledge_scope=self.knowledge_scope)
            if diagnostics.get('answer_stop'):
                trace.context['answer_stop'] = diagnostics['answer_stop']
            for call in diagnostics.get("calls", []):
                trace.providers.append({**{key: call[key] for key in ("provider", "model", "phase", "http", "seconds",
                                                                       "error", "quota") if key in call},
                                        "input_tokens": call.get("usage", {}).get("prompt_tokens"),
                                        "output_tokens": call.get("usage", {}).get("completion_tokens")})
        snapshot = {"version": CONTEXT_VERSION, "answer_version": self.answer_version,
                    **conversation.snapshot(),
                    "source_turn_ids": [str(row["id"]) for row in recent] if conversation.same else [],
                    "root_turn_id": root, "source_release": self.release,
                    "intent": "followup" if root else "independent_question",
                    "resolution": "resolved" if root else "standalone"}
        return answer, request, snapshot
