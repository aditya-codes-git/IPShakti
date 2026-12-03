import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / 'data' / 'processed' / 'corpus.json'


@pytest.fixture
def corpus():
    if not PATH.exists():
        pytest.skip('Run scripts/fetch_corpus.py first.')
    return json.loads(PATH.read_text(encoding='utf-8'))


def test_extraction_preserves_material_qualifiers(corpus):
    chunks = {c['id']: c['text'] for c in corpus['chunks']}
    assert 'unless' in chunks['patents-3-d'] and 'efficacy' in chunks['patents-3-d']
    assert 'mere admixture' in chunks['patents-3-e']
    assert 'traditional knowledge' in chunks['patents-3-p']
    assert 'preliminary and non-binding' in chunks['pct-article-33']
    assert 'substantive conditions of patentability' in chunks['pct-article-27']


def test_no_navigation_or_replacement_characters_in_chunks(corpus):
    for chunk in corpus['chunks']:
        assert '\ufffd' not in chunk['text']
        assert 'Main Menu' not in chunk['text']
        assert len(chunk['text']) >= 40


def test_five_distinct_authorities_with_explicit_dated_scope(corpus):
    assert {s['authority'] for s in corpus['sources']} == {'IP India', 'WIPO', 'Ministry of Ayush', 'FSSAI', 'National Biodiversity Authority'}
    assert all(s['review_status'] == 'technical_checked' for s in corpus['sources'])
    ayush = next(s for s in corpus['sources'] if s['topic'] == 'ayush')
    assert '2016' in ayush['version'] and 'not current licensing' in ayush['version']
    definition = next(c for c in corpus['chunks'] if c['id'] == 'fssai-aahara-b')['text']
    assert 'does not include' in definition and 'Schedule E-1' in definition and 'bhasma or pishti' in definition


def test_all_chunks_have_source_and_pinpoint(corpus):
    sources = {s['id'] for s in corpus['sources']}
    assert len({c['id'] for c in corpus['chunks']}) == len(corpus['chunks'])
    for chunk in corpus['chunks']:
        assert chunk['source_id'] in sources
        assert chunk['locator'].startswith(('Section ', 'Article ', 'FAQ ', 'Order paragraph '))
