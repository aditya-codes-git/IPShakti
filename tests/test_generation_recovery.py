"""Exercise real provider adapters and service recovery without live API calls."""
import json
from unittest.mock import Mock

import httpx
import pytest

from backend.config import Settings
from backend.corpus_profiles import PHASE1_RELEASE
from backend.generation import Generator, answer_json
from backend.generation_recovery import Budget, current_budget, GenerationBudgetExceeded
from backend.models import ChatRequest, Evidence, GeneratedAnswer
from backend.service import ChatService
from backend.repository import requested_locator_pattern


@pytest.mark.parametrize('body', [
    '{}', '{"claims":[],"limitations":[],"abstain":false}',
    '{"claims":[],"limitations":[],"abstain":"true"}',
    '{"claims":[],"limitations":[],"abstain":true,"extra":1}',
    '{"claims":[],"limitations":[],"abstain":true,"abstain":false}',
    '[]', 'not json',
])
def test_invalid_wire_answer_is_not_defaulted_into_abstention(body):
    with pytest.raises(ValueError):
        answer_json(body, GeneratedAnswer)


def setup_pipeline(monkeypatch, preferred, failure, fail_support=False, support_result=None, audit_failures=None):
    calls = []
    def handle(request):
        provider = 'groq' if request.url.host == 'api.groq.com' else 'nvidia'
        payload = json.loads(request.content)
        assert payload['response_format']['json_schema']['strict'] is True
        packet = json.loads(payload['messages'][1]['content'])
        support = 'claims' in packet
        calls.append((provider, 'support' if support else 'generation'))
        if support and audit_failures:
            return httpx.Response(audit_failures[provider], request=request, headers={'retry-after': '0'})
        if provider == preferred and (not fail_support or support):
            if failure == 'timeout':
                raise httpx.ReadTimeout('private provider detail', request=request)
            if failure == 'network':
                raise httpx.ConnectError('private provider detail', request=request)
            if isinstance(failure, int):
                return httpx.Response(failure, request=request)
            if failure == 'malformed_envelope':
                return httpx.Response(200, request=request, json={'choices': []})
            if failure == 'bad_message':
                return httpx.Response(200, request=request, json={'choices': [{'message': ['invalid'], 'finish_reason': 'stop'}]})
            if failure == 'safety_http':
                return httpx.Response(400, request=request, json={'error': {'code': 'content_policy_violation'}})
            if failure == 'refusal':
                message = {'content': None, 'refusal': 'Provider safety refusal'}
                finish = 'stop'
            else:
                message = {'content': '{}' if failure == 'empty' else 'invalid JSON'}
                finish = 'length' if failure == 'truncated' else 'content_filter' if failure == 'filter' else 'stop'
            return httpx.Response(200, request=request, json={'choices': [{'finish_reason': finish, 'message': message}]})
        if support:
            body = {'supported_claim_indices': list(range(len(packet['claims']))), 'unsupported_claim_indices': []}
            if support_result and len(packet['claims']) > 1:
                body = {'supported_claim_indices': [0] if support_result != 'none' else [],
                        'unsupported_claim_indices': [1] if support_result != 'none' else [0, 1]}
                if support_result == 'invalid_partition':
                    body['unsupported_claim_indices'] = [0, 1]
        else:
            source = packet['evidence'][0]
            body = {'claims': [{'text': 'Section 3(p) excludes traditional knowledge.',
                              'supporting_quote_id': source['passage_segments'][0]['quote_id']}], 'limitations': [], 'abstain': False}
            if support_result:
                body['claims'].append({'text': 'A patent guarantees food approval.', 'supporting_quote_id': source['passage_segments'][0]['quote_id']})
        return httpx.Response(200, request=request, json={'model': 'test', 'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps(body)}}]})
    original = httpx.Client
    monkeypatch.setattr('backend.generation.httpx.Client', lambda **kwargs: original(transport=httpx.MockTransport(handle)))
    settings = Settings(_env_file=None, database_url='test', groq_api_key='test', nvidia_api_key='test',
                        embedding_revision='test', corpus_release=PHASE1_RELEASE)
    repo = Mock()
    repo.search.return_value = [Evidence(id='p', title='Patents Act', locator='Section 3(p)',
        text='Traditional knowledge is excluded from patent protection.', url='https://example.org', jurisdiction='India', version='test', checked_on='2026-12-08')]
    embedder = Mock(); embedder.encode.return_value = [[.1] * 1024]
    service = ChatService(settings, repo, embedder, Generator(settings, 'groq'), Generator(settings, 'nvidia'), fallback_only_capacity=True)
    question = 'Compare Section 3(p) patent exclusions and traditional knowledge' if preferred == 'groq' else 'Explain Section 3(p) patent exclusions'
    return service, ChatRequest(question=question), calls


@pytest.mark.parametrize('preferred', ['groq', 'nvidia'])
@pytest.mark.parametrize('failure', [429, 500, 502, 503, 504, 401, 403, 400, 'timeout', 'network', 'empty', 'malformed', 'truncated', 'malformed_envelope', 'bad_message'])
def test_both_directions_recover_with_real_adapters(monkeypatch, preferred, failure):
    service, request, calls = setup_pipeline(monkeypatch, preferred, failure)
    result = service.chat(request)
    alternate = 'nvidia' if preferred == 'groq' else 'groq'
    assert result.status == 'answered'
    assert result.routing['used_provider'] == alternate
    assert calls[-1] == (alternate, 'support')
    assert calls.count((preferred, 'generation')) <= 2
    service.repository.search.assert_called_once()
    assert all('outcome' in attempt for attempt in result.routing['attempts'])
    assert 'private provider detail' not in result.model_dump_json()


@pytest.mark.parametrize('preferred', ['groq', 'nvidia'])
@pytest.mark.parametrize('failure', ['timeout', 'malformed', 429])
def test_support_check_failure_recovers_without_unchecked_claims(monkeypatch, preferred, failure):
    service, request, calls = setup_pipeline(monkeypatch, preferred, failure, fail_support=True)
    result = service.chat(request)
    assert result.status == 'answered'
    assert result.routing['used_provider'] == preferred
    assert result.routing['verification_provider'] != preferred
    assert calls.count((preferred, 'generation')) == 1
    assert calls.count(('nvidia' if preferred == 'groq' else 'groq', 'generation')) == 0


@pytest.mark.parametrize('failure', ['refusal', 'filter', 'safety_http'])
def test_explicit_safety_refusal_is_terminal(monkeypatch, failure):
    service, request, calls = setup_pipeline(monkeypatch, 'groq', failure)
    result = service.chat(request)
    assert result.status == 'abstained' and not result.claims
    assert calls == [('groq', 'generation')]


def test_budget_is_request_local_and_bounded():
    budget = Budget(float('inf'))
    for _ in range(12):
        budget.reserve()
    with pytest.raises(GenerationBudgetExceeded):
        budget.reserve()
    with pytest.raises(GenerationBudgetExceeded):
        Budget(0).reserve()
    assert current_budget.get() is None


def test_exhausted_request_budget_stops_before_http(monkeypatch):
    service, request, calls = setup_pipeline(monkeypatch, 'groq', 429)
    monkeypatch.setattr('backend.generation_recovery.Budget', lambda deadline: Budget(0))
    result = service.chat(request)
    assert result.status == 'unavailable' and not calls
    assert result.routing['attempts'][-1]['outcome'] == 'request_budget_exhausted'
    assert current_budget.get() is None


def test_sequential_questions_have_fresh_budgets(monkeypatch):
    service, request, _ = setup_pipeline(monkeypatch, 'groq', 429)
    for _ in range(7):
        assert service.chat(request).status == 'answered'
        assert current_budget.get() is None


def test_only_explicit_provisions_enter_exact_retrieval():
    assert requested_locator_pattern('Compare Section 3(p), Section 3(e) and Section 10') == r'^(section[[:space:]]+3\(p\)|section[[:space:]]+3\(e\)|section[[:space:]]+10)([[:space:]·]|$)'
    assert requested_locator_pattern('I used 10 plants and 3 ingredients') == 'a^'
    assert requested_locator_pattern('Section 10; DROP TABLE sources') == r'^(section[[:space:]]+10)([[:space:]·]|$)'


@pytest.mark.parametrize('support_result,expected', [('subset', 'answered'), ('none', 'abstained'), ('invalid_partition', 'unavailable')])
def test_partial_answer_is_explicit_and_rechecked(monkeypatch, support_result, expected):
    service, request, calls = setup_pipeline(monkeypatch, 'groq', 429, support_result=support_result)
    result = service.chat(request)
    assert result.status == expected
    if expected == 'answered':
        assert len(result.claims) == 1 and 'guarantees' not in result.model_dump_json()
        assert result.routing['answer_completeness'] == 'partial_verified'
        assert result.message.startswith('Partial answer:')
        assert result.routing['attempts'][-1]['stage'] == 'partial_support_check'
        assert calls.count(('nvidia', 'support')) == 3
    else:
        assert not result.claims


def test_dual_verifier_outage_does_not_regenerate_a_draft(monkeypatch):
    service, request, calls = setup_pipeline(monkeypatch, 'groq', None, fail_support=True, audit_failures={'groq':429,'nvidia':503})
    result = service.chat(request)
    assert result.status == 'unavailable' and not result.claims
    assert calls.count(('groq', 'generation')) == 1
    assert calls.count(('nvidia', 'generation')) == 0
    assert result.routing['failure_stage'] == 'support_check'
    assert result.routing['failure_reasons'] == ['provider_unavailable', 'rate_limited']
    assert result.routing['attempts'][0]['outcome'] == 'draft_not_verified'
    assert 'http_status' not in result.routing['attempts'][0]
