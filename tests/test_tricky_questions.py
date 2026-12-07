import json
from unittest.mock import Mock

import pytest

from backend.classification import asks_legal_relationship, route_topics
from backend.config import Settings
from backend.corpus_profiles import PHASE1_RELEASE
from backend.generation import Generator
from backend.models import ChatRequest, Evidence, GeneratedAnswer, GeneratedClaim, ProductFacts
from backend.quote_spans import SpanAnswer, quote_packet, resolve_answer, source_spans
from backend.service import ChatService
from backend.verification import verify


PROPRIETARY = 'Does ‘patent or proprietary Ayurvedic medicine’ mean the manufacturer owns a patent?'
RELATIONSHIP = 'If my herbal formulation gets a patent, does that automatically make its disease claims acceptable on an Ayurveda Aahara label?'


@pytest.mark.parametrize('question,expected', [
    (PROPRIETARY, ['ayush', 'patent']),
    ('What does patent or proprietary Ayurvedic medicine mean?', ['ayush']),
    ('Does patent/proprietary Unani medicine mean patent ownership?', ['ayush', 'patent']),
    (RELATIONSHIP, ['food', 'patent']),
])
def test_legal_term_variants_and_framework_comparisons(question, expected):
    assert route_topics(question, 'India', True) == expected


def evidence():
    return Evidence(id='evidence', title='Source', locator='Regulation 8',
                    text='A claim must preserve every stated condition. The application uses Form 11A, along with the fee. The certificate uses Form ‘12’.',
                    url='https://example.org', jurisdiction='India', version='snapshot', checked_on='2026-12-07')


def test_span_packet_preserves_all_text_and_does_not_duplicate_body():
    source = evidence()
    packet, spans = quote_packet([source])
    assert 'text' not in packet[0]
    assert ''.join(''.join(span.split()) for _, span in spans.values()) == ''.join(source.text.split())
    assert all(span in source.text for _, span in spans.values())


def test_long_span_partition_covers_conditions_and_end():
    text = ' '.join(f'Condition {i} applies unless exception {i} applies.' for i in range(500))
    spans = source_spans(text)
    assert ''.join(''.join(s.split()) for s in spans) == ''.join(text.split())
    assert all(15 <= len(s) <= 1600 and s in text for s in spans)


def test_unknown_or_misattributed_quote_id_is_rejected():
    _, spans = quote_packet([evidence()])
    for ident, ids in [('invented', ['evidence']), ('e1q1', ['other'])]:
        answer = SpanAnswer.model_validate({'claims': [{'text': 'A narrow claim.', 'evidence_ids': ids, 'supporting_quote_id': ident}]})
        with pytest.raises(ValueError):
            resolve_answer(answer, spans)


def test_generator_resolves_selected_span_to_exact_original_quote(monkeypatch):
    generator = Generator(Settings(_env_file=None, corpus_release=PHASE1_RELEASE))
    def request(system, packet, schema, tokens):
        quote_id = packet['evidence'][0]['passage_segments'][-1]['quote_id']
        assert quote_id in schema['$defs']['SpanClaim']['properties']['supporting_quote_id']['enum']
        body = {'claims': [{'text': 'The certificate uses Form 12.', 'evidence_ids': ['evidence'], 'supporting_quote_id': quote_id}], 'limitations': [], 'abstain': False}
        return {'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': json.dumps(body)}]}}]}
    monkeypatch.setattr(generator, '_request', request)
    result = generator.generate('Explain certificate forms', ProductFacts(), 'India', [evidence()], repair_feedback=['Correct the citation formatting.'])
    assert result.claims[0].supporting_quote.endswith('The certificate uses Form ‘12’.')
    assert result.claims[0].supporting_quote in evidence().text


@pytest.mark.parametrize('question', [RELATIONSHIP, 'What should Ayurveda Aahara labels say?'])
def test_stale_product_facts_do_not_change_general_guidance(question):
    source = evidence()
    repository = Mock(); repository.search.return_value = [source]
    embedder = Mock(); embedder.encode.return_value = [[1 / 32] * 1024]
    generator = Mock()
    generator.generate.return_value = GeneratedAnswer(claims=[GeneratedClaim(text='A narrow supported claim.', evidence_ids=[source.id], supporting_quote='A claim must preserve every stated condition.')])
    generator.check_support.return_value = True
    settings = Settings(_env_file=None, database_url='test', groq_api_key='test', embedding_revision='revision', corpus_release=PHASE1_RELEASE)
    request = ChatRequest(question=question, facts=ProductFacts(intended_use='cosmetic', formulation_basis='new', therapeutic_claims='no'))
    result = ChatService(settings, repository, embedder, generator).chat(request)
    assert result.status == 'answered'
    assert result.classification.category == 'Not yet classified'
    assert generator.generate.call_args.args[1] == ProductFacts()
    assert 'Cosmetic candidate' not in embedder.encode.call_args.args[0][0]


def test_actual_product_decision_still_requires_facts():
    assert not asks_legal_relationship('Can I patent my herbal tonic?')
    settings = Settings(_env_file=None, corpus_release=PHASE1_RELEASE)
    service = ChatService(settings, Mock(), Mock(), Mock())
    assert service.chat(ChatRequest(question='Can I patent my herbal tonic?')).status == 'clarification'


@pytest.mark.parametrize('failure', ['quote', 'schema', 'empty'])
def test_one_mechanical_correction_then_full_support_check(failure):
    source = evidence()
    good = GeneratedAnswer(claims=[GeneratedClaim(text='A narrow statement.', evidence_ids=[source.id], supporting_quote='A claim must preserve every stated condition.')])
    bad = (ValueError('invalid wire format') if failure == 'schema' else GeneratedAnswer() if failure == 'empty' else
           GeneratedAnswer(claims=[GeneratedClaim(text='A narrow statement.', evidence_ids=[source.id], supporting_quote='This quotation was invented by a model.')]))
    repo = Mock(); repo.search.return_value = [source]
    embedder = Mock(); embedder.encode.return_value = [[1 / 32] * 1024]
    generator = Mock(); generator.generate.side_effect = [bad, good]; generator.check_support.return_value = True
    settings = Settings(_env_file=None, database_url='test', groq_api_key='test', embedding_revision='test', corpus_release=PHASE1_RELEASE)
    response = ChatService(settings, repo, embedder, generator).chat(ChatRequest(question='Explain Ayurveda Aahara labelling'))
    assert response.status == 'answered' and generator.generate.call_count == 2
    assert generator.generate.call_args.kwargs['repair_feedback']
    generator.check_support.assert_called_once()


def test_mechanical_correction_cannot_loop_or_show_failed_claims():
    source = evidence()
    bad = GeneratedAnswer(claims=[GeneratedClaim(text='A narrow statement.', evidence_ids=[source.id], supporting_quote='This quotation was invented by a model.')])
    repo = Mock(); repo.search.return_value = [source]
    embedder = Mock(); embedder.encode.return_value = [[1 / 32] * 1024]
    generator = Mock(); generator.generate.return_value = bad
    settings = Settings(_env_file=None, database_url='test', groq_api_key='test', embedding_revision='test', corpus_release=PHASE1_RELEASE)
    response = ChatService(settings, repo, embedder, generator).chat(ChatRequest(question='Explain Ayurveda Aahara labelling'))
    assert response.status == 'abstained' and not response.claims
    assert generator.generate.call_count == 2
    generator.check_support.assert_not_called()


def test_explicit_abstention_is_not_retried_to_force_an_answer():
    source = evidence()
    repo = Mock(); repo.search.return_value = [source]
    embedder = Mock(); embedder.encode.return_value = [[1 / 32] * 1024]
    generator = Mock(); generator.generate.return_value = GeneratedAnswer(abstain=True)
    settings = Settings(_env_file=None, database_url='test', groq_api_key='test', embedding_revision='test', corpus_release=PHASE1_RELEASE)
    response = ChatService(settings, repo, embedder, generator).chat(ChatRequest(question='Explain Ayurveda Aahara labelling'))
    assert response.status == 'abstained'
    generator.generate.assert_called_once()


def test_unsupported_claim_is_not_retried_after_semantic_support_failure():
    source = evidence()
    repo = Mock(); repo.search.return_value = [source]
    embedder = Mock(); embedder.encode.return_value = [[1 / 32] * 1024]
    generator = Mock()
    generator.generate.return_value = GeneratedAnswer(claims=[GeneratedClaim(text='A narrow statement.', evidence_ids=[source.id], supporting_quote='A claim must preserve every stated condition.')])
    generator.check_support.return_value = False
    settings = Settings(_env_file=None, database_url='test', groq_api_key='test', embedding_revision='test', corpus_release=PHASE1_RELEASE)
    response = ChatService(settings, repo, embedder, generator).chat(ChatRequest(question='Explain Ayurveda Aahara labelling'))
    assert response.status == 'abstained'
    generator.generate.assert_called_once()


@pytest.mark.parametrize('claim,accepted', [
    ('The application under sub-section 2 of section 7 uses Form 11A.', True),
    ('The application under Section 7(2) uses Form 11A.', True),
    ('The application under sub-section 99 of section 7 uses Form 11A.', False),
    ('The application under Section 7(99) uses Form 11A.', False),
    ('Section 2 requires the application to use Form 11A.', False),
    ('Section 8 requires the application to use Form 11A.', False),
    ('Rule 19(2) describes the application.', True),
    ('Rule 19(99) describes the application.', False),
])
def test_subsection_and_explicit_cross_reference_integrity(claim, accepted):
    source = Evidence(id='r19', title='Amended Rules', locator='Rule 19 · PDF page 4',
                      text='(2) An application for obtaining certificate of origin under sub -section 2 of section 7 of the Act shall be made to the Biodiversity Management Committee along with the fee in Form 11A on web portal.',
                      url='https://example.org', jurisdiction='India', version='2025', checked_on='2026-12-07')
    answer = GeneratedAnswer(claims=[GeneratedClaim(text=claim, evidence_ids=[source.id], supporting_quote='An application for obtaining certificate of origin')])
    verified, errors = verify(answer, [source])
    assert bool(verified) == accepted
    assert bool(errors) != accepted
