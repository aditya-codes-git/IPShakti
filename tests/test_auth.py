from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient

from backend import auth
from backend.config import Settings
from backend.main import create_app

USER_ID = '00000000-0000-0000-0000-000000000001'


@pytest.fixture
def auth_client(monkeypatch):
    settings = Settings(
        _env_file=None, supabase_url='https://example.supabase.co',
        supabase_publishable_key='sb_publishable_test')
    monkeypatch.setattr(auth, 'get_settings', lambda: settings)
    monkeypatch.setattr('backend.main.get_settings', lambda: settings)
    pipeline = Mock()
    app = create_app(pipeline)
    return TestClient(app), pipeline


def mock_auth(monkeypatch, status=200, body=None, offline=False):
    original_client = httpx.Client

    def respond(request):
        assert str(request.url) == 'https://example.supabase.co/auth/v1/user'
        assert request.headers['apikey'] == 'sb_publishable_test'
        assert request.headers['authorization'] == 'Bearer test-session'
        if offline:
            raise httpx.ConnectError('private infrastructure details', request=request)
        return httpx.Response(status, json=body)

    monkeypatch.setattr(auth.httpx, 'Client', lambda **kwargs: original_client(
        **kwargs, transport=httpx.MockTransport(respond)))


@pytest.mark.parametrize('header', [None, '', 'Basic invalid', 'Bearer', 'Bearer a b', 'Bearer ' + 'x' * 8193])
def test_chat_denies_missing_or_malformed_session(auth_client, header):
    client, pipeline = auth_client
    response = client.post('/api/chat', json={'question': 'Explain Section 3(p)'},
                           headers={} if header is None else {'Authorization': header})
    assert response.status_code == 401
    pipeline.chat.assert_not_called()


def test_public_config_contains_only_public_credentials(auth_client):
    client, _ = auth_client
    response = client.get('/api/auth/config')
    assert response.status_code == 200
    assert response.json() == {'url': 'https://example.supabase.co', 'publishable_key': 'sb_publishable_test'}
    assert response.headers['cache-control'] == 'no-store'


def test_secret_key_never_exposed(auth_client, monkeypatch):
    monkeypatch.setattr(auth, 'get_settings', lambda: Settings(
        _env_file=None, supabase_url='https://example.supabase.co', supabase_publishable_key='sb_secret_private'))
    response = auth_client[0].get('/api/auth/config')
    assert response.status_code == 503
    assert 'sb_secret' not in response.text


@pytest.mark.parametrize('status,expected', [(401, 401), (403, 401), (429, 503), (500, 503)])
def test_provider_errors_fail_closed(auth_client, monkeypatch, status, expected):
    client, pipeline = auth_client
    mock_auth(monkeypatch, status, {'message': 'private provider error'})
    response = client.post('/api/chat', json={'question': 'Explain Section 3(p)'}, headers={'Authorization': 'Bearer test-session'})
    assert response.status_code == expected
    assert 'private provider error' not in response.text
    pipeline.chat.assert_not_called()


def test_auth_network_failure_fails_closed(auth_client, monkeypatch):
    mock_auth(monkeypatch, offline=True)
    response = auth_client[0].get('/api/auth/me', headers={'Authorization': 'Bearer test-session'})
    assert response.status_code == 503
    assert 'private infrastructure' not in response.text


@pytest.mark.parametrize('body', [
    {'id': USER_ID, 'role': 'anon'},
    {'id': USER_ID, 'role': 'authenticated', 'is_anonymous': True},
])
def test_anonymous_users_denied(auth_client, monkeypatch, body):
    mock_auth(monkeypatch, body=body)
    assert auth_client[0].get('/api/auth/me', headers={'Authorization': 'Bearer test-session'}).status_code == 401


def test_verified_user_can_access_chat(auth_client, monkeypatch):
    client, pipeline = auth_client
    mock_auth(monkeypatch, body={'id': USER_ID, 'role': 'authenticated', 'email': 'teammate@example.com'})
    response = client.get('/api/auth/me', headers={'Authorization': 'Bearer test-session'})
    assert response.status_code == 200
    assert response.json() == {'id': USER_ID, 'email': 'teammate@example.com'}
    assert response.headers['cache-control'] == 'private, no-store'
    # Prove the chat dependency accepts the same verified session before calling the service.
    pipeline.chat.side_effect = RuntimeError('reached protected service')
    with pytest.raises(RuntimeError, match='reached protected service'):
        client.post('/api/chat', json={'question': 'Explain Section 3(p)'}, headers={'Authorization': 'Bearer test-session'})
    pipeline.chat.assert_called_once()


def test_malformed_provider_body_fails_closed(auth_client, monkeypatch):
    mock_auth(monkeypatch, body={'id': 'invalid-uuid', 'role': 'authenticated'})
    assert auth_client[0].get('/api/auth/me', headers={'Authorization': 'Bearer test-session'}).status_code == 503
