"""Evaluate the replacement with synthetic prompts and isolated public archive evidence."""
import argparse
from collections import Counter
import json
from pathlib import Path
from time import monotonic

from backend.answer_policy import valid_packet
from backend.answering.corpus import ArchiveIndex, WARNING, archived_passages, cached_vectors
from backend.answering.inference import Inference
from backend.answering.pipeline import AnswerPipeline
from backend.config import Settings
from backend.embeddings import create_embedder
from backend.models import ChatRequest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--public-synthetic-only", action="store_true", required=True)
    parser.add_argument("--independent-audit", action="store_true")
    parser.add_argument("--audit-reasoning", action="store_true")
    parser.add_argument("--cache", type=Path, default=Path("tmp/answer-rebuild-vectors.sqlite"))
    args = parser.parse_args()
    if not args.output.name.endswith(".unverified.jsonl") or args.output.exists():
        parser.error("Use a new .unverified.jsonl output")
    settings = Settings(_env_file=".env.staging")
    if settings.app_env != "staging" or settings.embedding_backend != "cloudflare":
        parser.error("Use the isolated staging configuration with Cloudflare BGE-M3")
    cases = json.loads(args.cases.read_bytes())
    passages = list(archived_passages())
    embedder = create_embedder(settings)
    index = ArchiveIndex(passages, embedder, cached_vectors(passages, embedder, args.cache))
    print(WARNING, dict(Counter(p.topic for p in passages)), flush=True)
    inference = Inference(settings, independent_audit=args.independent_audit,
                          audit_reasoning=args.audit_reasoning)
    engine = AnswerPipeline(index, inference)
    try:
        with args.output.open("x", encoding="utf-8") as file:
            for case, scope, *questions in cases:
                history = []
                previous_clarification = None
                for question in questions:
                    started = monotonic()
                    trace = {}
                    response = engine.answer(ChatRequest(question=question, jurisdiction=scope), history, trace,
                                             previous_clarification=previous_clarification)
                    history.append(question)
                    previous_clarification = (response.clarification_questions[0].question
                                              if response.clarification_questions else None)
                    packet = response.model_dump(mode="json")
                    packet_valid = valid_packet(packet, scope)
                    if not packet_valid:
                        raise ValueError("Replacement produced an invalid packet")
                    record = {"case": case, "question": question, "scope": scope, "unverified": True,
                              "warning": WARNING, "seconds": round(monotonic() - started, 3),
                              "valid": packet_valid, "packet": packet, **trace}
                    file.write(json.dumps(record, ensure_ascii=False) + "\n")
                    file.flush()
                    print(case, response.status, record["seconds"], flush=True)
    finally:
        inference.close()
        index.db.close()


if __name__ == "__main__":
    main()
