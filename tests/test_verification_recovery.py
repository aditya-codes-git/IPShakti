"""Regression for the actual Groq correction 429 / NVIDIA verifier 503 incident."""
import json
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
from unittest.mock import Mock

import httpx
import pytest

from backend.config import Settings
from backend.corpus_profiles import PHASE1_RELEASE
from backend.generation import Generator, answer_json
from backend.generation_recovery import Budget, current_budget, pause_for_retry, retry_delay
from backend.models import ChatRequest, Evidence
from backend.quote_spans import SelectedSpanAnswer, quote_packet
from backend.service import ChatService
from backend.telemetry import provider_response, trace_request


def source():
    return Evidence(id='long-original-source-identity', title='Patents Act', locator='Section 3(p)',
        text='Traditional knowledge is excluded from patent protection. Every statutory condition must be preserved.',
        url='https://example.org', jurisdiction='India', version='snapshot', checked_on='2026-12-08')


def test_incident_recovers_same_nvidia_draft_without_regeneration(monkeypatch):
    calls, waits, clock = [], [], [100.0]
    monkeypatch.setattr('backend.generation_recovery.time.monotonic', lambda: clock[0])
    def sleep(delay):
        waits.append(delay); clock[0] += delay
    monkeypatch.setattr('backend.generation_recovery.time.sleep', sleep)
    def handle(request):
        provider = 'groq' if request.url.host == 'api.groq.com' else 'nvidia'
        packet = json.loads(json.loads(request.content)['messages'][1]['content'])
        stage = 'support' if 'claims' in packet else 'generation'
        calls.append((provider, stage))
        if provider == 'groq' and len(calls) == 2:
            return httpx.Response(429, request=request, headers={'retry-after': '60'})
        if provider == 'nvidia' and stage == 'support' and calls.count(('nvidia', 'support')) == 1:
            return httpx.Response(503, request=request, headers={'retry-after': '1'})
        if stage == 'support':
            body = {'supported_claim_indices': [0], 'unsupported_claim_indices': []}
        else:
            quote_id = 'invented' if provider == 'groq' else packet['evidence'][0]['passage_segments'][0]['quote_id']
            body = {'claims': [{'text': 'Section 3(p) excludes traditional knowledge.', 'supporting_quote_id': quote_id}], 'limitations': [], 'abstain': False}
        return httpx.Response(200, request=request, json={'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps(body)}}]})
    original = httpx.Client
    monkeypatch.setattr('backend.generation.httpx.Client', lambda **kw: original(transport=httpx.MockTransport(handle)))
    settings = Settings(_env_file=None, database_url='test', groq_api_key='test', nvidia_api_key='test', embedding_revision='test', corpus_release=PHASE1_RELEASE)
    repository = Mock(); repository.search.return_value = [source()]
    embedder = Mock(); embedder.encode.return_value = [[.1] * 1024]
    service = ChatService(settings, repository, embedder, Generator(settings, 'groq'), Generator(settings, 'nvidia'), fallback_only_capacity=True)
    result = service.chat(ChatRequest(question='Compare traditional knowledge patent exclusions'))
    assert result.status == 'answered'
    assert result.routing['used_provider'] == result.routing['verification_provider'] == 'nvidia'
    assert calls == [('groq', 'generation'), ('groq', 'generation'), ('nvidia', 'generation'), ('nvidia', 'support'), ('nvidia', 'support')]
    assert waits == [1]
    repository.search.assert_called_once(); embedder.encode.assert_called_once()
    assert current_budget.get() is None


@pytest.mark.parametrize('header,expected', [('2', 2), ('0', 0), ('nan', None), ('inf', None), ('bad', None)])
def test_retry_after_is_validated(header, expected):
    request = httpx.Request('POST', 'https://example.org')
    error = httpx.HTTPStatusError('private', request=request, response=httpx.Response(429, request=request, headers={'retry-after': header}))
    assert retry_delay(error) == expected


def test_retry_after_http_date_and_long_wait_bounds(monkeypatch):
    request = httpx.Request('POST', 'https://example.org')
    header = format_datetime(datetime.now(timezone.utc) + timedelta(seconds=60), usegmt=True)
    error = httpx.HTTPStatusError('private', request=request, response=httpx.Response(429, request=request, headers={'retry-after': header}))
    assert 58 <= retry_delay(error) <= 60
    token = current_budget.set(Budget(float('inf')))
    monkeypatch.setattr('backend.generation_recovery.time.sleep', lambda _: pytest.fail('Must not block for a long provider cooldown'))
    try:
        assert not pause_for_retry(error)
    finally:
        current_budget.reset(token)


def test_compaction_preserves_legal_text_dates_and_reviewed_tables():
    evidence = source()
    evidence.provenance = {'snapshot_id': 'operational-id', 'version_id': 'operational-version',
        'effective_from': '2020-01-01', 'effective_until': None, 'dates_verified': True,
        'tables': [{'review_state': 'legal_reviewed', 'artifact': {'units': 'mg', 'footnotes': ['Except where stated.']}},
                   {'review_state': 'technical_checked', 'artifact': {'secret_candidate': True}}]}
    packet, spans = quote_packet([evidence])
    assert packet[0]['id'] == 'e1' and evidence.id not in json.dumps(packet)
    assert packet[0]['provenance']['effective_from'] == '2020-01-01'
    assert packet[0]['provenance']['reviewed_tables'][0]['footnotes'] == ['Except where stated.']
    assert 'operational-id' not in json.dumps(packet) and 'secret_candidate' not in json.dumps(packet)
    assert ' '.join(segment['text'] for segment in packet[0]['passage_segments']) == evidence.text
    assert all(owner == evidence.id for owner, _ in spans.values())


def test_audit_keeps_full_passage_and_explicit_selected_quote(monkeypatch):
    from backend.models import VerifiedClaim
    evidence = source()
    generator = Generator(Settings(_env_file=None), 'nvidia')
    generator._request = Mock(return_value={'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': '{"supported_claim_indices":[0],"unsupported_claim_indices":[]}'}]}}]})
    claim = VerifiedClaim(text='Section 3(p) excludes traditional knowledge.', evidence_ids=[evidence.id], supporting_quote=evidence.text)
    assert generator.check_support([claim], [evidence])
    packet = generator._request.call_args.args[1]
    assert packet['claims'][0]['supporting_quote'] == evidence.text
    assert packet['evidence'][0]['text'] == evidence.text
    assert packet['claims'][0]['evidence_ids'] == [packet['evidence'][0]['id']]


def test_limits_field_cannot_bypass_claim_audit():
    with pytest.raises(ValueError):
        answer_json(json.dumps({'claims': [], 'limitations': ['A patent guarantees approval.'], 'abstain': True}), SelectedSpanAnswer)


def test_quota_telemetry_allows_only_numeric_approved_headers():
    request = httpx.Request('POST', 'https://example.org')
    response = httpx.Response(429, request=request, headers={'retry-after': '2', 'x-ratelimit-remaining-tokens': '0',
        'set-cookie': 'private-session', 'authorization': 'private-key', 'x-arbitrary': 'private-prompt'})
    with trace_request() as trace:
        provider_response('groq', response)
    output = json.dumps(trace.report())
    assert 'private-' not in output
    assert trace.providers[0]['x-ratelimit-remaining-tokens'] == 0
