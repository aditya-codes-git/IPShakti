from contextlib import asynccontextmanager
import json

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .config import ROOT, get_settings
from .embeddings import create_embedder
from .generation import Generator
from .models import ChatRequest, ChatResponse
from .repository import Repository
from .service import ChatService
from .usage import UsageBudget, usage_scope


def create_app(service=None):
    settings = get_settings()
    repository = Repository(settings)

    @asynccontextmanager
    async def lifespan(app):
        yield
        repository.close()

    app = FastAPI(title='IPShakti POC', version='0.1.0', lifespan=lifespan)
    app.state.chat_service = service or ChatService(
        settings, repository, create_embedder(settings), Generator(settings, budget=UsageBudget(
            pool=repository.pool if settings.database_url else None, scope=usage_scope(settings))))

    @app.get('/api/health')
    def health():
        return {'status': 'running', 'database_configured': bool(settings.database_url),
                'generation_configured': bool(settings.groq_api_key or settings.gemini_api_key), 'embedding_pinned': bool(settings.embedding_revision),
                'corpus_release': settings.corpus_release, 'embedding_backend': settings.embedding_backend,
                'note': 'Configuration flags are not live readiness checks.'}

    @app.get('/api/readiness')
    def readiness():
        try:
            count = repository.count()
            service = app.state.chat_service
            return {'ready': count > 0 and bool(service.last_successful_answer_at),
                    'indexed_chunks': count, 'model_loaded': app.state.chat_service.embedder._model is not None,
                    'embedding_ready': getattr(service.embedder, 'ready', service.embedder._model is not None),
                    'generation_live_tested': bool(service.last_successful_answer_at),
                    'last_successful_answer_at': service.last_successful_answer_at}
        except Exception:
            return {'ready': False, 'indexed_chunks': None, 'message': 'Database is not ready. Complete setup and ingestion.'}

    @app.post('/api/chat', response_model=ChatResponse)
    def chat(request: ChatRequest):
        return app.state.chat_service.chat(request)

    @app.get('/api/sources')
    def sources():
        corpus = json.loads((ROOT / 'data/processed/corpus.json').read_text(encoding='utf-8'))
        # Publish provenance, never embeddings or connection configuration.
        return {'release': corpus['release'], 'sources': [
            {key: source[key] for key in ('id', 'authority', 'title', 'url', 'version', 'topic')}
            for source in corpus['sources'] if source['active']]}

    frontend = ROOT / 'frontend' / 'dist'
    if frontend.exists():
        app.mount('/', StaticFiles(directory=frontend, html=True), name='frontend')
    return app


app = create_app()
