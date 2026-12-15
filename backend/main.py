from contextlib import asynccontextmanager
import json
import logging
from time import perf_counter

from fastapi import Depends, FastAPI, Response
from fastapi.responses import JSONResponse
from psycopg import OperationalError
from psycopg_pool import PoolTimeout, TooManyRequests
from fastapi.staticfiles import StaticFiles
from .request_safety import RequestSafetyMiddleware

from .config import ROOT, get_settings
from .embeddings import create_embedder
from .generation import Generator
from .models import ChatRequest, ChatResponse
from .repository import Repository
from .service import ChatService
from .corpus_profiles import PHASE1_RELEASE
from .auth import AuthUser, public_auth_config, require_user
from .conversations import ChatStore, conversation_router
from .media import media_router, MediaService
from .speech_jobs import SpeechJobs, speech_job_router
from .telemetry import trace_request, log_trace
from .staging import staging_gate
from .knowledge import KnowledgeStore, knowledge_router
from .operations import Operations, operations_router
from .source_pdfs import router as source_pdf_router


def create_app(service=None):
    settings = get_settings()
    repository = Repository(settings)
    operations = Operations(repository)
    development_service = None
    production_service = None
    if service is None and settings.staging_answer_rebuild:
        from .answering.staging import StagingAnswerService
        development_service = StagingAnswerService.load(settings)

    @asynccontextmanager
    async def lifespan(app):
        if service is None and settings.database_url:
            repository.pool  # Start warming one connection without blocking app startup.
        logging.getLogger('uvicorn.error').info('retrieval_configuration backend=%s model=%s release=%s cloudflare_configured=%s',
            settings.embedding_backend, settings.embedding_model, settings.corpus_release,
            bool(settings.cloudflare_account_id and settings.cloudflare_api_token))
        try:
            yield
        finally:
            if development_service is not None:
                development_service.close()
            if production_service is not None:
                production_service.close()
            repository.close()

    app = FastAPI(title='IPShakti', version='0.1.0', lifespan=lifespan)
    async def database_unavailable(request, error):
        logging.getLogger('uvicorn.error').warning('database_unavailable exception_type=%s',type(error).__name__)
        return JSONResponse(status_code=503,content={'detail':'Database temporarily unavailable. Retry shortly; reopen the chat to check saved messages.'},headers={'Retry-After':'5','Cache-Control':'private, no-store'})
    for error_type in (OperationalError,PoolTimeout,TooManyRequests):
        app.add_exception_handler(error_type,database_unavailable)
    app.state.chat_service = service or development_service or ChatService(
        settings, repository, create_embedder(settings), Generator(settings),
        fallback_generator=Generator(settings, provider='nvidia') if settings.nvidia_api_key else None,
        fallback_only_capacity=True)
    if service is None and settings.production_answer_proof:
        from .answering.production import ProductionProofService
        production_service = ProductionProofService(settings, repository, app.state.chat_service)
        app.state.chat_service = production_service
    @app.middleware('http')
    async def request_measurements(request, call_next):
        with trace_request(sink=operations.record) as trace:
            started = perf_counter()
            status = 500
            try:
                response = None
                if settings.app_env == 'staging':
                    response = await staging_gate(request, settings.staging_access_token,
                        local_http=settings.staging_local_http,
                        require_access_code=settings.staging_require_access_code)
                if response is None:
                    response = await call_next(request)
                status = response.status_code
                response.headers['X-Request-ID'] = trace.request_id
                response.headers['X-Content-Type-Options'] = 'nosniff'
                response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
                response.headers['X-Frame-Options'] = 'DENY'
                if request.scope.get('path','').startswith('/api/'):
                    response.headers.setdefault('Cache-Control', 'private, no-store')
                if settings.app_env == 'staging':
                    response.headers['X-Robots-Tag'] = 'noindex, nofollow, noarchive'
                    response.headers['Cache-Control'] = 'private, no-store'
                return response
            finally:
                route = getattr(request.scope.get('route'), 'path', 'unmatched')
                if not request.scope.get('ipshakti_stream_metrics'):
                    log_trace(trace, environment=settings.app_env, operation=route,
                        http_status=status, elapsed_ms=(perf_counter()-started)*1000)

    from .research import ResearchStore, research_router
    archive_service = production_service if production_service and production_service.archive_ids else None
    research_store = ResearchStore(repository)
    source_lookup = development_service.source_passages if development_service is not None else None
    if archive_service:
        def source_lookup(source_id):
            return archive_service.source_passages(source_id) or research_store.source(source_id)
    app.include_router(research_router(research_store, source_lookup=source_lookup))
    source_validator = archive_service.evidence_still_available if archive_service else None
    chat_store=ChatStore(repository, source_validator=source_validator,
                         answer_service=production_service or development_service)
    app.include_router(conversation_router(chat_store, app.state.chat_service, settings))
    app.include_router(media_router(settings))
    app.include_router(speech_job_router(settings,SpeechJobs(chat_store,MediaService(settings),
        validator=source_validator or (repository.evidence_still_eligible if settings.knowledge_enabled else None))))
    app.include_router(knowledge_router(KnowledgeStore(repository),settings))
    app.include_router(operations_router(settings,operations))
    app.include_router(source_pdf_router)

    @app.get('/api/health')
    def health():
        from .conversation_context import CONTEXT_VERSION, ANSWER_VERSION
        info = {'status': 'running', 'environment': settings.app_env,'knowledge_enabled':settings.knowledge_enabled,
                'knowledge_extra_release':settings.knowledge_extra_release or None,
                'context_policy':CONTEXT_VERSION, 'answer_version':ANSWER_VERSION,
                'dialogue_routing':'semantic_v1','clarification':'adaptive_v1','clarification_gate':'product_context_v1',
                'operations':'bounded_v1','source_readiness':'eligible_v1',
                'response_streaming':'verified_ndjson_v1','speech_jobs':True,'chat_tools':'search_rename_pin_v1','label_regions':True,
                'retrieval_policy':settings.retrieval_policy,
                'features': {name: getattr(settings, 'feature_'+name) for name in ('voice_input','tts','label_review','fact_suggestions')}, 'database_configured': bool(settings.database_url),
                'generation_configured': bool(settings.groq_api_key or settings.nvidia_api_key), 'embedding_pinned': bool(settings.embedding_revision),
                'model_routing': 'difficulty_rules_v1', 'answer_languages': ['en', 'hi', 'hi-Latn', 'mr'],
                'media_configured': bool(settings.groq_api_key), 'speech_model': settings.speech_model,
                'dedicated_language_configured':bool(settings.groq_language_api_key),
                'language_model':settings.groq_language_model if settings.groq_language_api_key else settings.groq_model,
                'vision_model': settings.vision_model, 'facts_model': settings.facts_model,
                'tts_model': settings.tts_model, 'tts_languages': ['en'],
                'corpus_release': settings.corpus_release, 'embedding_backend': settings.embedding_backend,
                'embedding_model': settings.embedding_model,
                'cloudflare_configured': bool(settings.cloudflare_account_id and settings.cloudflare_api_token),
                'note': 'Configuration flags are not live readiness checks.'}
        if development_service is not None:
            info.update(development_service.metadata, answer_version=development_service.answer_version,
                        corpus_release=settings.answer_corpus_release, knowledge_extra_release=None,
                        dialogue_routing='answer_rebuild', retrieval_policy='archive_hybrid',
                        model_routing='answer_rebuild')
        if production_service is not None:
            info.update(production_service.metadata, answer_version=production_service.answer_version,
                        dialogue_routing='answer_proof', retrieval_policy='eligible_hybrid',
                        model_routing='answer_proof')
        return info

    @app.get('/api/readiness')
    def readiness():
        try:
            if development_service is not None:
                count = development_service.metadata['indexed_passages']
                return {**development_service.metadata, 'ready': count > 0, 'indexed_chunks': count,
                        'generation_live_tested': bool(development_service.last_successful_answer_at),
                        'last_successful_answer_at': development_service.last_successful_answer_at}
            if production_service is not None:
                count = (production_service.metadata['indexed_passages'] if production_service.archive_ids else
                         operations.inventory()['eligible_passages'])
                tested = bool(production_service.last_successful_answer_at)
                return {**production_service.metadata, 'ready': bool(count and tested), 'indexed_chunks': count,
                        'generation_live_tested': tested,
                        'last_successful_answer_at': production_service.last_successful_answer_at}
            snapshot = operations.inventory()
            count = snapshot['eligible_passages']
            service = app.state.chat_service
            return {'ready': count is not None and count > 0 and bool(service.last_successful_answer_at),
                    'indexed_chunks': count, 'model_loaded': app.state.chat_service.embedder._model is not None,
                    'embedding_ready': getattr(service.embedder, 'ready', service.embedder._model is not None),
                    'generation_live_tested': bool(service.last_successful_answer_at),
                    'last_successful_answer_at': service.last_successful_answer_at}
        except Exception:
            return {'ready': False, 'indexed_chunks': None, 'message': 'Database is not ready. Complete setup and ingestion.'}

    @app.post('/api/chat', response_model=ChatResponse)
    def chat(request: ChatRequest, response: Response, user: AuthUser = Depends(require_user)):
        response.headers['Cache-Control'] = 'private, no-store'
        pipeline = app.state.chat_service
        result = pipeline.respond(request, [])[0] if callable(getattr(type(pipeline), 'respond', None)) else pipeline.chat(request)
        from .answer_policy import enforce_packet
        result = enforce_packet(result, request.jurisdiction)
        from .telemetry import current_trace
        trace = current_trace.get()
        if trace is not None:
            trace.context.update(application_status=result.status,language_status=result.language_status,
                retrieval_mode=result.retrieval.get('mode'))
        return result

    @app.get('/api/auth/config')
    def auth_config(response: Response):
        response.headers['Cache-Control'] = 'no-store'
        return public_auth_config()

    @app.get('/api/auth/me')
    def auth_me(response: Response, user: AuthUser = Depends(require_user)):
        response.headers['Cache-Control'] = 'private, no-store'
        return user

    @app.get('/api/sources')
    def sources():
        if development_service is not None:
            return development_service.sources()
        if production_service and production_service.archive_ids:
            return production_service.sources()
        corpus_path = ROOT / ('deployment/phase1-corpus.json' if settings.corpus_release == PHASE1_RELEASE else 'data/processed/corpus.json')
        corpus = json.loads(corpus_path.read_text(encoding='utf-8'))
        if corpus['release'] != settings.corpus_release:
            return {'release': settings.corpus_release, 'sources': [], 'error': 'Source manifest does not match selected release.'}
        if settings.knowledge_enabled and (settings.knowledge_extra_release or settings.knowledge_channel):
            inventory=repository.source_inventory()
            authorities={source['id']:source['authority'] for source in corpus['sources']}
            eligible=[source for source in inventory if source['eligible_passages']]
            return {'release':settings.knowledge_channel or corpus['release'],
                    'supplementary_release':None if settings.knowledge_channel else settings.knowledge_extra_release,
                    'indexed_passages':sum(source['eligible_passages'] for source in eligible),
                    'coverage':'Reviewed package only' if settings.knowledge_channel else corpus.get('scope'),'sources':[
                        {**{key:source[key] for key in ('id','title','url','version','topic')},
                         'authority':authorities.get(source['id'],source['title'].split(' · ')[0])}
                        for source in eligible]}
        # Publish provenance, never embeddings or connection configuration.
        return {'release': corpus['release'], 'indexed_passages': len(corpus['chunks']),
                'coverage': corpus.get('scope') if settings.corpus_release == PHASE1_RELEASE else None, 'sources': [
            {key: source[key] for key in ('id', 'authority', 'title', 'url', 'version', 'topic')}
            for source in corpus['sources'] if source['active']]}

    frontend = ROOT / 'frontend' / 'dist'
    if frontend.exists():
        app.mount('/', StaticFiles(directory=frontend, html=True), name='frontend')
    # Added last so input guards run before URL-based middleware and body parsing.
    app.add_middleware(RequestSafetyMiddleware)
    return app


app = create_app()
