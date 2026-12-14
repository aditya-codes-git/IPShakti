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
