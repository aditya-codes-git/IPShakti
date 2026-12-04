import json

import httpx
import pytest

from backend.config import Settings
from backend.generation import Generator
from backend.models import GeneratedAnswer


def test_groq_is_primary_and_keeps_credentials_isolated(monkeypatch):
    calls = []
    def handle(request):
        calls.append(request)
        return httpx.Response(200, request=request, json={
            'model': 'groq-test', 'choices': [{'finish_reason': 'stop',
                'message': {'content': json.dumps({'claims': [], 'limitations': [], 'abstain': True})}}]})
    original = httpx.Client
    monkeypatch.setattr('backend.generation.httpx.Client', lambda **kwargs: original(transport=httpx.MockTransport(handle)))
    generator = Generator(Settings(_env_file=None, groq_api_key='test-groq', gemini_api_key='test-gemini'))
    data = generator._request('system', {}, GeneratedAnswer.model_json_schema(), 512)
    assert len(calls) == 1 and calls[0].url.host == 'api.groq.com'
    assert calls[0].headers['Authorization'] == 'Bearer test-groq'
    assert 'x-goog-api-key' not in calls[0].headers
    assert 'test-gemini' not in calls[0].content.decode()
    schema = json.loads(calls[0].content)['response_format']['json_schema']
    assert schema['strict'] is True
    assert schema['schema']['additionalProperties'] is False
    assert set(schema['schema']['required']) == set(schema['schema']['properties'])
    assert schema['schema']['$defs']['GeneratedClaim']['additionalProperties'] is False
    assert schema['schema']['properties']['claims']['maxItems'] == 5
    assert schema['schema']['$defs']['GeneratedClaim']['properties']['evidence_ids']['maxItems'] == 4
    GeneratedAnswer.model_validate_json(data['candidates'][0]['content']['parts'][0]['text'])
    assert generator.last_provider == 'groq'


@pytest.mark.parametrize('failure', ['timeout', 401, 429, 503, 'length'])
def test_primary_failure_propagates_to_service_without_transport_retry(monkeypatch, failure):
    calls = []
    def handle(request):
        calls.append(request)
        if failure == 'timeout':
            raise httpx.ReadTimeout('test', request=request)
        if failure == 'length':
            return httpx.Response(200, request=request, json={'choices': [{'finish_reason': 'length'}]})
        return httpx.Response(failure, request=request)
    original = httpx.Client
    monkeypatch.setattr('backend.generation.httpx.Client', lambda **kwargs: original(transport=httpx.MockTransport(handle)))
    generator = Generator(Settings(_env_file=None, groq_api_key='test-groq', gemini_api_key='test-gemini'))
    with pytest.raises((httpx.HTTPError, ValueError)):
        generator._request('system', {}, {}, 512)
    assert len(calls) == 1
