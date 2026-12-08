import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from tokenizers import Tokenizer

from backend.classification import route_topics
from backend.config import Settings
from backend.corpus_profiles import PHASE1_RELEASE
from backend.embeddings import CloudflareEmbedder, CF_MODEL, CF_REVISION
from backend.models import ChatRequest, Evidence, GeneratedAnswer, GeneratedClaim
from backend.service import ChatService
from backend.verification import pinpoint_supported, source_quote
from scripts.build_phase1_corpus import clean_page, sections, split_provision, TOKENIZER
from scripts.index_phase1 import valid_vector

ROOT = Path(__file__).resolve().parents[1]


def test_footnote_cleanup_preserves_normal_whitespace_and_conditions():
    page = '3. General requirements.\n' + ' ' * 30 + '\nProvided that natural vitamins may be declared.\n8. Disease claims prohibited.'
    assert 'Provided that' in clean_page(page) and '8. Disease' in clean_page(page)
    page = '6. Persons entitled.\n' + ' ' * 30 + '\n1. Subs. by Act 15 of 2005.'
    assert clean_page(page) == '6. Persons entitled.'


def test_duplicate_and_missing_provisions_stop_build():
    with pytest.raises(ValueError, match='Duplicate'):
        list(sections('1. First\n1. Second', r'^(\d+)\.', [(0, 1)]))
    with pytest.raises(ValueError, match='count changed'):
        list(sections('1. First', r'^(\d+)\.', [(0, 1)], [1, 2]))


@pytest.mark.parametrize('question,jurisdiction,expected', [
    ('How do I file a PCT application?', 'India', ['pct']),
    ('What does FSSAI say about Ayurveda Aahara labelling?', 'India', ['food']),
    ('Explain patent protection and FSSAI food claims', 'India', ['food', 'patent']),
    ('What is a certificate of origin for cultivated medicinal plants?', 'India', ['biodiversity']),
    ('What does patent or proprietary medicine mean?', 'India', ['ayush']),
    ('Give the latest fees for my patent', 'India', []),
    ('Is my herbal product exempt from ABS approval?', 'India', ['biodiversity']),
    ('What dose should a patient take?', 'India', []),
    ('Explain section 3(p)', 'International', []),
])
def test_expanded_routes_stay_within_screened_scope(question, jurisdiction, expected):
    assert route_topics(question, jurisdiction, True) == expected


def test_old_release_keeps_old_coverage():
    assert route_topics('What are all the regulations for Ayurveda Aahara?', 'India') == []
    assert route_topics('Explain Ayurveda Aahara labelling requirements', 'India') == []


def test_release_profile_does_not_allow_arbitrary_vectors():
    settings = Settings(_env_file=None, embedding_backend='cloudflare', embedding_model=CF_MODEL,
                        embedding_revision=CF_REVISION, corpus_release=PHASE1_RELEASE)
    CloudflareEmbedder(settings)
    with pytest.raises(ValueError):
        CloudflareEmbedder(settings.model_copy(update={'embedding_revision': 'different-model'}))
    assert valid_vector([1 / 32] * 1024)
    assert not valid_vector([True] * 1024)
    assert not valid_vector([0.0] * 1024)


def test_mixed_topics_keep_evidence_from_both_and_apply_version_limits():
    settings = Settings(_env_file=None, database_url='test', groq_api_key='test',
                        embedding_revision=CF_REVISION, corpus_release=PHASE1_RELEASE)
    def evidence(ident):
        return Evidence(id=ident, title='Source', locator='Section', text='This exact quoted statement supports a narrow claim.',
                        url='https://example.org', jurisdiction='India', version='test', checked_on='2026-12-07')
    repo = Mock()
    repo.search.side_effect = [[evidence('food')], [evidence('patent')]]
    embedder = Mock(); embedder.encode.return_value = [[1 / 32] * 1024]
    generator = Mock()
    generator.generate.return_value = GeneratedAnswer(claims=[GeneratedClaim(text='A narrow claim.', evidence_ids=['food'], supporting_quote='This exact quoted statement supports a narrow claim.')])
    generator.check_support.return_value = True
    response = ChatService(settings, repo, embedder, generator).chat(ChatRequest(question='Explain patent protection and FSSAI food claims'))
    assert response.status == 'answered' and response.retrieval['topics'] == ['food', 'patent']
    assert {e.id for e in generator.generate.call_args.args[3]} == {'food', 'patent'}
    assert any('1 August 2024' in text for text in response.limitations)


def test_screened_corpus_retains_cross_page_exceptions_and_amendment():
    path = ROOT / 'data/processed/phase1/screened-corpus.json'
    if not path.exists():
        pytest.skip('Build screened corpus first')
    corpus = json.loads(path.read_text(encoding='utf-8'))
    food = [c for c in corpus['chunks'] if 'phase1-5f5' in c['source_id']]
    rule3 = ' '.join(c['text'] for c in food if c.get('parent_provision') == 'Regulation 3')
    rule13 = ' '.join(c['text'] for c in food if c.get('parent_provision') == 'Regulation 13')
    assert 'twenty-four' in rule3 and 'Provided that natural vitamins' in rule3
    assert 'ONLY FOR DIETARY USE' in rule13 and 'parenteral' in rule13
    assert not any(c.get('parent_provision') == 'Rule 19' and c['source_id'].startswith('phase1-nba-rules-2024') for c in corpus['chunks'])
    rule19 = next(c for c in corpus['chunks'] if c.get('parent_provision') == 'Rule 19')
    assert 'Form 11A' in rule19['text'] and 'web portal' in rule19['text']
    assert not any('draft' in s['title'].lower() for s in corpus['sources'])
    tokenizer = Tokenizer.from_file(str(TOKENIZER / 'tokenizer.json'))
    sources = {s['id']: s for s in corpus['sources']}
    for chunk in corpus['chunks']:
        text = sources[chunk['source_id']]['title'] + '\n' + chunk['locator'] + '\n' + chunk['text']
        assert len(tokenizer.encode(text).ids) <= 1024


def test_long_provision_splitting_preserves_end_and_overlap():
    tokenizer = Tokenizer.from_file(str(TOKENIZER / 'tokenizer.json'))
    text = ' '.join('Condition number ' + str(i) + '.' for i in range(1000))
    pieces = split_provision(text, 'Source\nSection\n', tokenizer)
    assert len(pieces) > 1 and pieces[-1].endswith('999.')
    assert all(piece in text for piece in pieces)
    assert all(pieces[i][-100:] in pieces[i + 1] for i in range(len(pieces) - 1))


@pytest.mark.parametrize('source_locator,claim_locator,expected', [
    ('Regulation 13 · PDF pages 16–17', 'Regulation 13', True),
    ('Regulation 13 · PDF pages 16–17', 'Regulation 99', False),
    ('Guideline 3.3 · PDF pages 8–9', 'Guideline 3.3', True),
    ('Guideline 3.3 · PDF pages 8–9', 'Guideline 3.4', False),
    ('Section 11A · PDF pages 14–15', 'Section 11', False),
])
def test_new_and_amended_pinpoints_cannot_be_invented(source_locator, claim_locator, expected):
    evidence = Evidence(id='x', title='Source', locator=source_locator, text='A source provision.',
                        url='https://example.org', jurisdiction='India', version='snapshot', checked_on='2026-12-07')
    assert pinpoint_supported(claim_locator, evidence) == expected


def test_quote_typography_returns_actual_source_span_without_word_repair():
    text = 'The certificate shall be generated in Form ‘12’. It is not an approval.'
    assert source_quote("generated in Form '12'.", text) == 'generated in Form ‘12’.'
    assert source_quote('It is an approval.', text) is None
    assert source_quote("generated in Form '11'.", text) is None
    assert source_quote('certificate ... generated', text) is None
    assert source_quote('IN FORM ‘12’', text) == 'in Form ‘12’'
