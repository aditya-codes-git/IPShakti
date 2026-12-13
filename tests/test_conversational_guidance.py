"""Replay the reported exchange against real indexed text with controlled availability."""
import json
from pathlib import Path
from unittest.mock import Mock
import pytest
from backend.models import Evidence
from tests.test_m3_flow import pipeline, turn


@pytest.fixture
def chat():
    engine, repo, _, _ = pipeline()
    engine.dialogue_interpreter = Mock()
    engine.dialogue_interpreter.decide.side_effect = AssertionError('unexpected model call')
    data = json.loads(Path('deployment/phase1-corpus.json').read_text(encoding='utf8'))
    sources = {s['id']:s for s in data['sources']}
    docs = [Evidence(**{**sources[c['source_id']], **c}) for c in data['chunks']
            if sources[c['source_id']]['topic'] in ('food','ayush')]
    repo.search_lexical.side_effect = lambda q, *args, **kwargs: [
        d for d in docs if d.locator.split(' · ')[0] in q]
    return engine, repo, docs


def oil(engine, rows, last='No'):
    for phrase in ('Which category does my herbal oil belong to?', 'Food', last):
        answer = turn(engine, rows, phrase)
    return answer


def test_oil_answer_and_continuation(chat):
    engine, _, _ = chat
    rows = []
    answer = oil(engine, rows)
    assert answer.status == 'answered'
    assert 'food' in answer.message.lower() and '?' in answer.message
    assert not any(i.id in ('review_abs','review_ip','review_marketing') for i in answer.coverage)
    assert {e.locator.split(' · ')[0] for e in answer.evidence} >= {'Regulation 2','Regulation 3'}
    for claim in answer.claims:
        assert any(claim.supporting_quote in e.text and e.id in claim.evidence_ids for e in answer.evidence)
    follow = turn(engine, rows, 'I use it for cooking.')
    assert 'cooking' in follow.message.lower() and follow.claims and follow.message != answer.message
    assert follow.context['product_id'] == answer.context['product_id']
    changed = turn(engine, rows, "Actually, it's a cosmetic.")
    assert not changed.claims and not changed.evidence


@pytest.mark.parametrize('failure',['withdrawn','changed','offline'])
def test_missing_support_never_grants_category(chat, failure):
    engine, repo, docs = chat
    if failure == 'withdrawn':
        repo.evidence_still_eligible.return_value = False
    elif failure == 'changed':
        for item in docs:
            item.text = 'Changed provision. Verify again.'
    else:
        repo.search_lexical.side_effect = TimeoutError()
    answer = oil(engine, [])
    assert answer.status == 'abstained' and not answer.claims and not answer.evidence
    assert '?' in answer.message and not answer.coverage


def test_disease_claim_conflict(chat):
    answer = oil(chat[0], [], 'Yes')
    assert answer.context['assessment_v2']['route'] == 'unresolved'
    assert any(e.locator.startswith('Regulation 8 ') for e in answer.evidence)
    assert 'claim' in answer.message.lower()


def test_medicine_buttons_keep_drug_definitions_separate(chat):
    engine, _, _ = chat
    rows = []
    turn(engine, rows, 'Which category does my herbal oil belong to?')
    turn(engine, rows, 'reply', {'intended_use':'Medicine'})
    result = turn(engine, rows, 'reply', {'formulation_basis':'New formulation'})
    assert result.status == 'answered'
    assert {e.locator.split(' · ')[0] for e in result.evidence} == {'Section 3(a)', 'Section 3(h)(i)'}
    assert 'alone does not settle' in result.message


def test_strict_channel_never_uses_snapshot_guidance(chat):
    engine, repo, _ = chat
    engine.settings.knowledge_channel = 'reviewed'
    repo.reviewed_clauses.return_value = []
    result = oil(engine, [])
    assert not result.claims and not result.evidence
    repo.search_lexical.assert_not_called()
