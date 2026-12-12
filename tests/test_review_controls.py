from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from backend.release_gate import Attestation, Relation, validate_graph
from backend.service import ChatService
from scripts.watch_knowledge import due


def test_daily_and_weekly():
    rows = [{'cadence_days':1},{'cadence_days':7}]
    assert due(rows,date(2026,12,14)) == rows
    assert due(rows,date(2026,12,15)) == rows[:1]


@pytest.mark.parametrize('field,value',[('rights_reference',''),('tables_verified',False),
                                        ('references_complete',False),('cadence_days',8)])
def test_incomplete_attestation(field,value):
    data = dict(id='one',preparer=uuid4(),rights_reference='fixture rights',decision_reference='fixture review',
                authority_role='binding',cadence_days=1,dependencies=[],tables_verified=True,references_complete=True)
    with pytest.raises(ValueError):
        Attestation(**{**data, field:value})


def test_intervals_and_exact_reference():
    start = date(2024,1,1)
    a = dict(instrument='act',language='en',jurisdiction='India',locator='Rule 1',
             original_text='Rule 2 applies',effective_from=start,effective_until=None)
    b = dict(a,locator='Rule 2')
    link = Relation(source='a',target='b',kind='defines',evidence='Rule 2',start_offset=0,end_offset=6,
                    effective_from=start,mandatory=True)
    units = [SimpleNamespace(id='a',dependencies=['b']),SimpleNamespace(id='b',dependencies=[])]
    validate_graph(dict(a=a,b=b),units,[link])
    for invalid in [dict(b,locator=' rule  1'),dict(b,effective_from=date(2025,1,1)),dict(b,jurisdiction='International')]:
        with pytest.raises(ValueError):
            validate_graph(dict(a=a,b=invalid),units,[link])
    with pytest.raises(ValueError):
        validate_graph(dict(a=a,b=b),units,[link.model_copy(update={'evidence':'Rule 3'})])


def test_revocation_during_localization():
    service = SimpleNamespace(settings=SimpleNamespace(knowledge_channel='pilot',corpus_release='fixture'),
                              repository=Mock())
    response = SimpleNamespace(evidence=[SimpleNamespace(id='x')],retrieval={'manifest':'first'},request_id='test')
    request = SimpleNamespace(jurisdiction='India',legal_as_of=None)
    service.repository.evidence_still_eligible.side_effect = [False,RuntimeError()]
    for _ in range(2):
        result = ChatService._recheck_package(service,response,request)
        assert result.status=='abstained' and not result.evidence and not result.claims
        service.repository.evidence_still_eligible.assert_called_with({'x'},None,manifest='first')


def test_only_staging_reviewer_can_select():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.knowledge import knowledge_router, require_user
    admin, reviewer = uuid4(), uuid4()
    settings = SimpleNamespace(knowledge_enabled=True,knowledge_channel='pilot',app_env='production',
        knowledge_admin_user_ids=str(admin),knowledge_legal_reviewer_user_ids=str(reviewer))
    store = Mock()
    assert not any('/packages/' in r.path for r in knowledge_router(store,settings).routes)
    settings.app_env='staging'
    app=FastAPI()
    app.include_router(knowledge_router(store,settings))
    app.dependency_overrides[require_user] = lambda: SimpleNamespace(id=admin)
    with TestClient(app) as client:
        assert client.post('/api/knowledge/packages/select',
                           json={'digest':'a'*64,'expected':None}).status_code==403
    store.repository.pool.connection.assert_not_called()


def test_page_diff_preserves_positions_and_flags_scans():
    from scripts.diff_review_sources import compare
    result=compare(['Preamble','Rule 1','','Schedule'],['Preamble','Rule 2','','Schedule','Form'])
    assert result['inspect_sparse_pages']
    assert result['changes']==[
        dict(change='replace',previous_pages=[2],next_pages=[2]),
        dict(change='insert',previous_pages=[],next_pages=[5])]


def test_mislabelled_notices_remain_on_hold(tmp_path,monkeypatch):
    from scripts import collect_review_sources as intake
    from backend.knowledge_models import digest
    monkeypatch.setattr(intake,'ARCHIVE',tmp_path)
    body=b'%PDF-synthetic draft'
    (tmp_path/digest(body)).write_bytes(body)
    monkeypatch.setattr(intake,'extract',lambda *args: dict(page_leads={'patent':[1]}))
    for ident in ('patents-rules-b','patents-rules-d'):
        row=intake.collect(dict(id=ident,url='https://ipindia.gov.in/test',format='pdf',
                                expected_sha256=digest(body),terms=['patent']))
        assert row['status']=='archived' and row['review']=='hold' and not row['serving']
