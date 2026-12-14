"""Loopback browser check for the isolated answer pipeline. Synthetic prompts only."""
import argparse
from collections import defaultdict
from pathlib import Path
from time import monotonic
from uuid import UUID

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
import uvicorn

from backend.answer_policy import enforce_packet
from backend.answering.corpus import ArchiveIndex, archived_passages, cached_vectors
from backend.answering.inference import Inference
from backend.answering.pipeline import AnswerPipeline
from backend.config import ROOT, Settings
from backend.conversations import SavedTurnRequest
from backend.embeddings import create_embedder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8769)
    parser.add_argument("--public-synthetic-only", required=True, action="store_true")
    args = parser.parse_args()
    settings = Settings(_env_file=ROOT / ".env.staging")
    if settings.app_env != "staging" or settings.embedding_backend != "cloudflare":
        parser.error("Use the isolated staging configuration and Cloudflare embeddings")
    passages = list(archived_passages())
    embedder = create_embedder(settings)
    index = ArchiveIndex(passages, embedder, cached_vectors(passages, embedder,
                         Path("tmp/answer-rebuild-vectors.sqlite")))
    inference = Inference(settings)
    engine = AnswerPipeline(index, inference)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    sessions = defaultdict(list)

    @app.post("/preview/{conversation_id}")
    async def turn(conversation_id: UUID, request: SavedTurnRequest):
        started = monotonic()
        turns = sessions[conversation_id, request.jurisdiction]
        prior = [item["question"] for item in turns[-4:]]
        previous_clarification = turns[-1]["clarification"] if turns else None
        if reply := request.clarification_reply:
            if (not turns or reply.turn_id != turns[-1]["id"] or not previous_clarification
                    or [a.question_id for a in reply.answers] != ["review_missing_fact"]):
                raise HTTPException(409, "That preview clarification is no longer current.")
            request = request.model_copy(update={"question": reply.answers[0].answer})
        trace = {}
        result = enforce_packet(engine.answer(request, prior, trace,
                               previous_clarification=previous_clarification), request.jurisdiction)
        turns.append({"id": request.id, "question": request.question,
                      "clarification": result.clarification_questions[0].question
                          if result.clarification_questions else None})
        return {"answer": result, "trace": trace, "seconds": round(monotonic() - started, 3)}

    app.mount("/", StaticFiles(directory=ROOT / "frontend/dist", html=True), name="frontend")
    try:
        uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="info")
    finally:
        index.db.close()
        inference.close()


if __name__ == "__main__":
    main()
