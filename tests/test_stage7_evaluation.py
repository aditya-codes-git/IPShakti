import json
from pathlib import Path
from backend.models import ChatResponse, Classification, Evidence, VerifiedClaim
from evaluation.stage7 import inspect_answer


def answer():
    return ChatResponse(status='answered',message='Explanation',jurisdiction='India',
        classification=Classification(category='General',rationale='General question'),corpus_release='synthetic',request_id='test',
        evidence=[Evidence(id='source',title='Synthetic',locator='Section 1',text='A narrow source passage.',url='https://ipindia.gov.in/test',
            version='Synthetic',checked_on='2026-12-09',jurisdiction='India',review_status='technical_checked',score=1)],
        claims=[VerifiedClaim(text='A narrow explanation.',evidence_ids=['source'],supporting_quote='A narrow source passage.')])


def test_quality_gate_catches_empty_answer_wrong_language_and_false_quote():
    original=answer()
    assert all(inspect_answer(original,{'statuses':['answered'],'claims':True}).values())
    original.claims[0].supporting_quote='Invented quotation'
    assert not inspect_answer(original,{'statuses':['answered']})['quotes_match_cited_passages']
    assert not inspect_answer(original,{'statuses':['answered'],'language':'hi-Latn'})['language']
    original.claims=[]
    assert not inspect_answer(original,{'statuses':['answered'],'claims':True})['has_checked_claims']


def test_development_cases_are_explicitly_unreviewed_and_cover_distinct_paths():
    data=json.loads(Path('evaluation/stage7-cases.json').read_text(encoding='utf-8'))
    ids=[case['id'] for case in data['cases']]
    assert len(ids)==len(set(ids))==12
    assert data['review_status']=='unreviewed'
    assert {'hinglish','followup-chain','compound','injection'}<=set(ids)
