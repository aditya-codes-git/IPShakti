import httpx
import pytest

from backend.config import Settings
from backend.generation import Generator


def provider_with_statuses(monkeypatch, statuses):
    calls = []
    def handle(request):
        calls.append(request)
        status = statuses[min(len(calls) - 1, len(statuses) - 1)]
        return httpx.Response(status, json={'modelVersion': 'test-model', 'error': {'status': 'UNAVAILABLE'}}, request=request)
    original = httpx.Client
    monkeypatch.setattr('backend.generation.httpx.Client', lambda **kwargs: original(transport=httpx.MockTransport(handle)))
    monkeypatch.setattr('backend.generation.time.sleep', lambda _: None)
    return Generator(Settings(_env_file=None, gemini_api_key='test-only'), provider='gemini'), calls


def test_transient_overload_retries_once(monkeypatch):
    provider, calls = provider_with_statuses(monkeypatch, [503, 200])
    provider._request('system', {'question': 'public test'}, {}, 64)
    assert len(calls) == 2 and provider.last_model_version == 'test-model'


def test_persistent_overload_does_not_loop(monkeypatch):
    provider, calls = provider_with_statuses(monkeypatch, [503])
    with pytest.raises(httpx.HTTPStatusError):
        provider._request('system', {}, {}, 64)
    assert len(calls) == 2


def test_quota_error_is_not_retried(monkeypatch):
    provider, calls = provider_with_statuses(monkeypatch, [429])
    with pytest.raises(httpx.HTTPStatusError):
        provider._request('system', {}, {}, 64)
    assert len(calls) == 1
