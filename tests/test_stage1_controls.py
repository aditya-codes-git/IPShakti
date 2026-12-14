"""Stage 1 safety-control proofs; synthetic data and transports only."""
import json
import logging
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.config import Settings
from backend import main
from backend.staging import COOKIE, valid_cookie
from backend.telemetry import observed, provider_usage, trace_request, log_trace


def staging_settings(**overrides):
    values = dict(_env_file=None, app_env='staging', staging_project_ref='teststage',
        staging_access_token='synthetic-stage-password-32-characters',
        supabase_url='https://teststage.supabase.co',
        database_url='postgresql://postgres.teststage:synthetic@aws-0.pooler.supabase.com/postgres')
    return Settings(**{**values, **overrides})


@pytest.mark.parametrize('overrides', [
    {'staging_project_ref':'xommarllszldagpeeija'},
    {'supabase_url':'https://xommarllszldagpeeija.supabase.co'},
    {'database_url':'postgresql://postgres.xommarllszldagpeeija:private-password@aws-0.pooler.supabase.com/postgres'},
    {'staging_access_token':''},
    {'database_url':'https://postgres:synthetic@db.teststage.supabase.co/postgres'},
])
def test_staging_fails_closed_on_mixed_or_missing_configuration(overrides):
    with pytest.raises(ValidationError) as error:
        staging_settings(**overrides)
    assert 'private-password' not in str(error.value)


def test_staging_accepts_matching_direct_or_pooler_identity():
    assert staging_settings().app_env == 'staging'
    assert staging_settings(database_url='postgresql://postgres:synthetic@db.teststage.supabase.co/postgres')


def test_staging_gate_does_not_replace_application_auth(monkeypatch):
    settings = staging_settings()
    monkeypatch.setattr(main, 'get_settings', lambda: settings)
    app = main.create_app(Mock())
    with TestClient(app, base_url='https://staging.test') as client:
        denied = client.get('/api/auth/config')
        assert denied.status_code == 401
        assert denied.headers['x-robots-tag'].startswith('noindex')
        assert 'sb_publishable' not in denied.text
        assert client.get('/robots.txt').text == 'User-agent: *\nDisallow: /\n'
        assert client.get('/healthz').text == 'ok'
        assert client.get('/healthz').headers['cache-control'] == 'private, no-store'
        assert client.post('/staging/access', data={'password':'wrong'}).status_code == 401
        granted = client.post('/staging/access', data={'password':settings.staging_access_token}, follow_redirects=False)
        assert granted.status_code == 303
        assert 'httponly' in granted.headers['set-cookie'].lower()
        assert 'secure' in granted.headers['set-cookie'].lower()
        assert valid_cookie(client.cookies.get(COOKIE), settings.staging_access_token)
        # Team gate only opens the surface; a real Supabase user remains required.
        assert client.get('/api/auth/me').status_code == 401


def test_staging_can_skip_team_code_without_bypassing_account_auth(monkeypatch):
    settings = staging_settings(staging_require_access_code=False, staging_access_token='')
    monkeypatch.setattr(main, 'get_settings', lambda: settings)
    with TestClient(main.create_app(Mock()), base_url='https://staging.test') as client:
        metadata = client.get('/api/health')
        assert metadata.status_code == 200
        assert metadata.json()['environment'] == 'staging'
        assert metadata.headers['x-robots-tag'].startswith('noindex')
        assert client.get('/robots.txt').text == 'User-agent: *\nDisallow: /\n'
        assert client.get('/healthz').text == 'ok'
        assert client.get('/api/auth/me').status_code == 401
        assert client.post('/api/chat', json={'question': 'Synthetic probe'}).status_code == 401
        assert client.post('/staging/access', follow_redirects=False).status_code == 303


def test_skipping_team_code_still_requires_an_isolated_database():
    with pytest.raises(ValidationError):
        staging_settings(staging_require_access_code=False, staging_access_token='',
                         database_url='postgresql://postgres:synthetic@db.other.supabase.co/postgres')


def test_trace_has_numeric_usage_without_prompt_or_provider_body(caplog):
    @observed('synthetic_stage')
    def operation(secret):
        provider_usage('groq', 'generation', {'prompt_tokens':12,'completion_tokens':7,'private':'do-not-log'})
        return secret
    with caplog.at_level(logging.INFO, logger='uvicorn.error'):
        with trace_request() as trace:
            assert operation('confidential formula') == 'confidential formula'
            log_trace(trace, environment='development', operation='/api/chat', http_status=200, elapsed_ms=4)
    assert trace.stages[0]['stage'] == 'synthetic_stage'
    assert trace.providers[0]['input_tokens'] == 12
    assert 'confidential formula' not in caplog.text and 'do-not-log' not in caplog.text


def test_trace_contexts_are_independent_and_unknown_usage_is_not_zero():
    with trace_request() as outer:
        provider_usage('groq', 'tts', characters=120)
        with trace_request() as inner:
            provider_usage('nvidia', 'generation')
    assert outer.request_id != inner.request_id
    assert len(outer.providers) == len(inner.providers) == 1
    assert inner.providers[0]['input_tokens'] is None
    assert 'characters' in outer.providers[0]


def test_trace_records_failure_without_exception_payload():
    @observed('synthetic_stage')
    def fail():
        raise ValueError('private failure detail')
    with trace_request() as trace:
        with pytest.raises(ValueError):
            fail()
    assert trace.stages[0]['outcome'] == 'error'
    assert 'private failure detail' not in json.dumps(trace.report())


def test_gate_cookie_expiry_tampering_and_rotation():
    from backend.staging import signature, LIFETIME
    from time import time
    now = str(int(time()))
    secret = 'synthetic-team-secret'
    assert valid_cookie(now+'.'+signature(secret,now),secret)
    assert not valid_cookie(now+'.'+signature(secret,now),secret+'rotated')
    assert not valid_cookie(now+'.tampered',secret)
    old = str(int(time())-LIFETIME-10)
    future = str(int(time())+60)
    assert not valid_cookie(old+'.'+signature(secret,old),secret)
    assert not valid_cookie(future+'.'+signature(secret,future),secret)


def test_local_http_cookie_opt_in_cannot_weaken_remote_staging():
    from fastapi import FastAPI, Request
    from backend.staging import staging_gate
    app = FastAPI()
    @app.middleware('http')
    async def gate(request: Request, call_next):
        return await staging_gate(request,'synthetic-team-secret',local_http=True) or await call_next(request)
    # TestClient's peer is 'testclient', never a real loopback peer.
    with TestClient(app,base_url='http://localhost') as client:
        result = client.post('/staging/access',data={'password':'synthetic-team-secret'},follow_redirects=False)
        assert 'secure' in result.headers['set-cookie'].lower()


def test_provider_attempt_failure_logs_identifier_and_type_not_payload():
    import httpx
    class Provider:
        provider = 'groq'
        settings = SimpleNamespace(groq_model='synthetic-model')
        @observed('provider_request')
        def request(self, system, packet):
            response = httpx.Response(429,request=httpx.Request('POST','https://provider.test'))
            raise httpx.HTTPStatusError('private response payload',request=response.request,response=response)
    with trace_request() as trace:
        with pytest.raises(httpx.HTTPStatusError):
            Provider().request('instruction template',{'question':'private formula'})
    attempt = trace.attempts[0]
    assert attempt['http_status'] == 429 and attempt['outcome'] == 'error'
    assert attempt['model'] == 'synthetic-model'
    assert len(attempt['prompt_sha256']) == 64
    assert 'private' not in json.dumps(trace.report())


def test_optional_media_kill_switches_require_auth_and_stop_before_work():
    from backend.auth import require_user, AuthUser
    from backend.media import media_router
    from fastapi import FastAPI
    from uuid import uuid4
    settings = Settings(_env_file=None,feature_tts=False,feature_voice_input=False,
        feature_label_review=False,feature_fact_suggestions=False)
    app = FastAPI()
    app.include_router(media_router(settings))
    with TestClient(app) as client:
        for path in ('speak','transcribe','extract-label','suggest-facts'):
            assert client.post('/api/media/'+path,content=b'not a valid payload').status_code == 401
        app.dependency_overrides[require_user] = lambda: AuthUser(id=uuid4())
        for path in ('speak','transcribe','extract-label','suggest-facts'):
            result = client.post('/api/media/'+path,content=b'not a valid payload')
            assert result.status_code == 503
            assert result.json()['detail'] == 'This optional feature is temporarily disabled.'
