"""Workflow, trust-boundary and date-selection checks. No legal accuracy claim."""
from contextlib import contextmanager
from datetime import date
import hashlib
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.auth import AuthUser,require_user
from backend.config import Settings
from backend.knowledge import KnowledgeStore,eligibility_sql,knowledge_router
from backend.knowledge_models import ReviewDecision,SourceCandidate,StructuredTable,TableReview,identity


def test_source_recheck_reuses_transaction_without_another_pool_checkout():
    from backend.repository import Repository
    repository=Repository(Settings(_env_file=None,knowledge_enabled=True))
    repository._pool=Mock()
    repository._pool.connection.side_effect=AssertionError('Nested checkout would exhaust the pool')
    connection=Mock()
    connection.execute.return_value.fetchall.return_value=[{'id':'current'}]
    assert repository.evidence_still_eligible({'current'},connection=connection)
    assert not repository.evidence_still_eligible({'revoked'},connection=connection)
    repository._pool.connection.assert_not_called()


@pytest.mark.parametrize('url',['http://ipindia.gov.in/x','https://ipindia.gov.in.evil.test/x',
    'https://127.0.0.1/x','https://user:password@ipindia.gov.in/x','https://ipindia.gov.in:8443/x'])
def test_official_source_boundary(url):
    with pytest.raises(ValidationError):
        SourceCandidate(title='Official test source',authority='IP India',url=url,topic='patent')


def test_dates_and_table_review_require_explicit_checks():
    with pytest.raises(ValidationError):
        ReviewDecision(action='legal_approve',revision=0,notes='Review notes that are long enough')
    with pytest.raises(ValidationError):
        TableReview(action='legal_approve',notes='Units were not independently checked')
    with pytest.raises(ValidationError):
        StructuredTable(page=1,bbox=(0,0,10,10),extraction_method='synthetic',cells=[{'row':0,'column':0,'text':'10 mg','bbox':(5,0,2,3)}])
    with pytest.raises(ValidationError):
        SourceCandidate(title='Private document',authority='IP India',url='https://ipindia.gov.in/test',topic='patent',origin='private_upload')


def test_admin_routes_do_not_trust_user_metadata_or_client_role():
    admin,stranger=uuid4(),uuid4()
    settings=Settings(_env_file=None,knowledge_enabled=True,knowledge_admin_user_ids=str(admin))
    store=Mock()
    app=FastAPI();app.include_router(knowledge_router(store,settings))
    with TestClient(app) as client:
        assert client.get('/api/knowledge/snapshots').status_code==401
        app.dependency_overrides[require_user]=lambda:AuthUser(id=stranger)
        assert client.get('/api/knowledge/snapshots').status_code==403
        assert client.post('/api/knowledge/snapshots',json={'role':'admin'}).status_code==403
        app.dependency_overrides[require_user]=lambda:AuthUser(id=admin)
        assert client.get('/api/knowledge/access').json()=={'enabled':True,'admin':True,'legal_reviewer':False}
    assert not store.mock_calls


def test_legal_review_is_not_granted_to_admin():
    store=KnowledgeStore(Mock())
    decision=ReviewDecision(action='legal_approve',revision=0,notes='Synthetic review notes',effective_from=date(2020,1,1),dates_verified=True)
    with pytest.raises(HTTPException) as error:
        store.decide('not-used',decision,uuid4(),legal=False)
    assert error.value.status_code==403
    assert not store.repository.mock_calls


@pytest.fixture
def knowledge_db():
    if os.environ.get('IPShakti_TEST_DATABASE')!='1':
        pytest.skip('Explicit staging database opt-in required.')
    import psycopg
    from psycopg.rows import dict_row
    settings=Settings(_env_file=Path('.env.staging'))
    assert settings.app_env=='staging'
    conn=psycopg.connect(settings.database_url,sslmode='require',connect_timeout=12,row_factory=dict_row)
    @contextmanager
    def connection():
        with conn.transaction():
            yield conn
    store=KnowledgeStore(SimpleNamespace(pool=SimpleNamespace(connection=connection)))
    try:
        yield conn,store
    finally:
        conn.rollback();conn.close()


def seed(conn,with_chunks=False):
    doc,snap1,snap2,provision,version1,version2=[identity(str(uuid4())) for _ in range(6)]
    body=b'%PDF-1.7 synthetic fixture, not an authoritative document'
    conn.execute("insert into ipshakti.knowledge_documents values (%s,'Synthetic','Test authority','act','India','en','patent','https://ipindia.gov.in/test')",(doc,))
    for snap in (snap1,snap2):
        conn.execute("""insert into ipshakti.knowledge_snapshots(id,document_id,official_url,declared_hash,hash_kind,body,body_sha256,media_type,state)
          values (%s,%s,'https://ipindia.gov.in/test',%s,'raw_document',%s,%s,'application/pdf','technical_checked')""",
          (snap,doc,hashlib.sha256(body).hexdigest(),body,hashlib.sha256(body).hexdigest()))
    conn.execute("insert into ipshakti.knowledge_provisions values (%s,%s,'Section 1')",(provision,doc))
    for ver,snap in ((version1,snap1),(version2,snap2)):
        chunk=None
        if with_chunks:
            source=identity('source',snap)
            chunk=identity('chunk',snap)
            conn.execute("""insert into ipshakti.sources(id,title,url,jurisdiction,topic,version,checked_on,review_status,active,sha256)
              values (%s,'Synthetic fixture','https://ipindia.gov.in/test','India','patent','Synthetic',current_date,'technical_checked',true,%s)""",(source,'0'*64))
            import json
            conn.execute("""insert into ipshakti.chunks(id,source_id,locator,content,release,embedding_revision,embedding)
              values (%s,%s,'Section 1','Synthetic statutory wording','knowledge-test','knowledge-test',%s::extensions.vector)""",(chunk,source,json.dumps([1.0]+[0.0]*1023)))
        conn.execute("""insert into ipshakti.knowledge_versions(id,provision_id,snapshot_id,original_text,text_sha256,extraction_method,state,chunk_id,legacy_release)
          values (%s,%s,%s,'Synthetic statutory wording',%s,'synthetic','technical_checked',%s,%s)""",
          (ver,provision,snap,hashlib.sha256(b'Synthetic statutory wording').hexdigest(),chunk,'knowledge-test' if with_chunks and ver==version1 else None))
    return version1,version2,snap1


def decision(action,revision,**kwargs):
    return ReviewDecision(action=action,revision=revision,notes='Synthetic independent review fixture; not real legal approval',**kwargs)


def test_review_activation_supersession_and_historical_intervals(knowledge_db):
    conn,store=knowledge_db
    old,new,_=seed(conn);actor=uuid4()
    store.decide(old,decision('legal_approve',0,effective_from=date(2020,1,1),dates_verified=True),actor,legal=True)
    store.decide(old,decision('activate',1),actor,legal=True)
    store.decide(new,decision('legal_approve',0,effective_from=date(2024,1,1),dates_verified=True),actor,legal=True)
    with pytest.raises(HTTPException) as error:
        store.decide(new,decision('activate',1),actor,legal=True)
    assert error.value.status_code==409
    store.decide(old,decision('supersede',2,effective_from=date(2020,1,1),effective_until=date(2024,1,1),successor_id=new),actor,legal=True)
    store.decide(new,decision('activate',1),actor,legal=True)
    for when,expected in [(date(2023,12,31),old),(date(2024,1,1),new),(date(2026,12,8),new)]:
        rows=conn.execute("""select id from ipshakti.knowledge_versions where id=any(%s) and state in ('active','superseded')
          and dates_verified and effective_from<=%s and (effective_until is null or %s<effective_until)""",([old,new],when,when)).fetchall()
        assert [r['id'] for r in rows]==[expected]
    with pytest.raises(HTTPException):
        store.decide(new,decision('quarantine',0),actor)
    assert conn.execute("select count(*) as n from ipshakti.knowledge_events where entity_id=any(%s)",([old,new],)).fetchone()['n']==5


def test_immutable_original_and_append_only_audit(knowledge_db):
    import psycopg
    conn,store=knowledge_db
    old,_,snap=seed(conn)
    assert store.original(snap)[0].startswith(b'%PDF-')
    for statement,params in [
        ("update ipshakti.knowledge_versions set original_text='tampered' where id=%s",(old,)),
        ("update ipshakti.knowledge_snapshots set body='tampered' where id=%s",(snap,))]:
        with pytest.raises(psycopg.errors.RaiseException):
            with conn.transaction():conn.execute(statement,params)
    store.decide(old,decision('quarantine',0),uuid4())
    with pytest.raises(psycopg.errors.RaiseException):
        with conn.transaction():conn.execute("delete from ipshakti.knowledge_events where entity_id=%s",(old,))


def test_both_searches_use_identical_fail_closed_policy():
    historical=eligibility_sql(date(2024,1,1))
    assert 'dates_verified' in historical and 'effective_until' in historical
    assert 'legacy_release=c.release' not in historical
    assert "kt.state<>'legal_reviewed'" in historical
    assert 'legacy_release=c.release' in eligibility_sql(None)


def test_actual_rrf_and_text_queries_obey_legal_intervals_and_quarantine(knowledge_db):
    from backend.repository import Repository
    conn,store=knowledge_db
    old,new,_=seed(conn,with_chunks=True);actor=uuid4()
    settings=Settings(_env_file=None,knowledge_enabled=True,corpus_release='knowledge-test',embedding_revision='knowledge-test')
    repository=Repository(settings);repository._pool=store.repository.pool
    vector=[1.0]+[0.0]*1023
    # A newly extracted/technical candidate cannot enter the serving snapshot.
    expected_old=conn.execute('select chunk_id from ipshakti.knowledge_versions where id=%s',(old,)).fetchone()['chunk_id']
    assert [e.id for e in repository.search_lexical('synthetic statutory','India','patent')]==[expected_old]
    assert repository.search_lexical('synthetic statutory','India','patent',date(2023,1,1))==[]
    # An explicit provision may be retrieved without keyword/semantic overlap,
    # but must obey the identical release/review/date boundary in both modes.
    exact = 'Explain Section 1 entirelyunrelatedwords'
    assert [e.id for e in repository.search_lexical(exact,'India','patent')]==[expected_old]
    assert [e.id for e in repository.search(exact,[0.0,1.0]+[0.0]*1022,'India','patent')]==[expected_old]
    assert repository.search_lexical(exact,'India','patent',date(2023,1,1))==[]
    assert repository.search(exact,[0.0,1.0]+[0.0]*1022,'India','patent',date(2023,1,1))==[]
    store.decide(old,decision('legal_approve',0,effective_from=date(2020,1,1),dates_verified=True),actor,legal=True)
    store.decide(old,decision('activate',1),actor,legal=True)
    store.decide(new,decision('legal_approve',0,effective_from=date(2024,1,1),dates_verified=True),actor,legal=True)
    store.decide(old,decision('supersede',2,effective_from=date(2020,1,1),effective_until=date(2024,1,1),successor_id=new),actor,legal=True)
    store.decide(new,decision('activate',1),actor,legal=True)
    expected_new=conn.execute('select chunk_id from ipshakti.knowledge_versions where id=%s',(new,)).fetchone()['chunk_id']
    for when,expected in [(date(2023,12,31),expected_old),(date(2024,1,1),expected_new)]:
        assert [e.id for e in repository.search('synthetic statutory',vector,'India','patent',when)]==[expected]
        assert [e.id for e in repository.search_lexical('synthetic statutory','India','patent',when)]==[expected]
    # An attached table is never eligible merely because its provision is active.
    from psycopg.types.json import Jsonb
    table=identity(str(uuid4()))
    snap=conn.execute('select snapshot_id from ipshakti.knowledge_versions where id=%s',(new,)).fetchone()['snapshot_id']
    conn.execute('''insert into ipshakti.knowledge_tables(id,snapshot_id,version_id,page,payload,payload_sha256)
      values (%s,%s,%s,1,%s,%s)''',(table,snap,new,Jsonb({'cells':[],'synthetic':True}),'0'*64))
    assert repository.search_lexical('synthetic statutory','India','patent',date(2024,1,1))==[]

    store.review_table(table,TableReview(action='legal_approve',notes='Synthetic checked table fixture',cells_units_footnotes_checked=True),actor,legal=True)
    assert [e.id for e in repository.search('synthetic statutory',vector,'India','patent',date(2024,1,1))]==[expected_new]
    store.review_table(table,TableReview(action='quarantine',notes='Synthetic table quarantine fixture'),actor)
    assert repository.search('synthetic statutory',vector,'India','patent',date(2024,1,1))==[]
    store.decide(new,decision('quarantine',2),actor)
    assert repository.search('synthetic statutory',vector,'India','patent',date(2024,1,1))==[]
    assert repository.search_lexical('synthetic statutory','India','patent',date(2024,1,1))==[]


def test_official_fetch_revalidates_redirects_and_rejects_wrong_format(monkeypatch):
    import httpx
    import backend.source_watch as watch
    original=httpx.Client
    calls=[]
    def redirect(request):
        calls.append(str(request.url))
        return httpx.Response(302,headers={'Location':'http://127.0.0.1/private'})
    monkeypatch.setattr(watch.httpx,'Client',lambda **kwargs: original(transport=httpx.MockTransport(redirect),**kwargs))
    with pytest.raises(ValueError):watch.fetch_official('https://ipindia.gov.in/test',True)
    assert len(calls)==1
    monkeypatch.setattr(watch.httpx,'Client',lambda **kwargs: original(transport=httpx.MockTransport(lambda r:httpx.Response(200,content=b'not a pdf')),**kwargs))
    with pytest.raises(ValueError):watch.fetch_official('https://ipindia.gov.in/test',True)
    monkeypatch.setattr(watch,'MAX_BYTES',4)
    with pytest.raises(ValueError):watch.fetch_official('https://ipindia.gov.in/test')


def test_reviewed_publication_is_explicit_immutable_and_retrievable(knowledge_db):
    from scripts.publish_knowledge_release import publish
    from backend.repository import Repository
    conn,store=knowledge_db
    version,other,_=seed(conn);actor=uuid4();release='knowledge-synthetic-'+uuid4().hex
    from backend.embeddings import CF_MODEL,CF_REVISION
    settings=Settings(_env_file=None,app_env='staging',staging_project_ref='synthetic',
        supabase_url='https://synthetic.supabase.co',staging_access_token='synthetic-team-password-32-characters',
        database_url='postgresql://postgres:synthetic@db.synthetic.supabase.co/postgres',
        knowledge_enabled=True,knowledge_extra_release=release,knowledge_legal_reviewer_user_ids=str(actor),
        corpus_release='knowledge-test-base',embedding_backend='cloudflare',embedding_model=CF_MODEL,embedding_revision=CF_REVISION)
    embedder=Mock();embedder.encode.return_value=[[1.0]+[0.0]*1023]
    tokenizer=SimpleNamespace(encode=lambda text:SimpleNamespace(ids=[1,2,3]))
    with pytest.raises(ValueError):publish(store,settings,release,[version],actor,embedder,tokenizer)
    embedder.encode.assert_not_called()
    store.decide(version,decision('legal_approve',0,effective_from=date(2020,1,1),dates_verified=True),actor,legal=True)
    store.decide(version,decision('activate',1),actor,legal=True)
    result=publish(store,settings,release,[version],actor,embedder,tokenizer)
    assert result['status']=='published_not_selected'
    assert publish(store,settings,release,[version],actor,embedder,tokenizer)['status']=='already_published'
    assert embedder.encode.call_count==1
    with pytest.raises(ValueError):publish(store,settings,release,[other],actor,embedder,tokenizer)
    repository=Repository(settings);repository._pool=store.repository.pool
    evidence=repository.search_lexical('synthetic statutory','India','patent',date(2024,1,1))
    assert len(evidence)==1 and evidence[0].provenance['dates_verified'] is True
    assert evidence[0].provenance['effective_from']=='2020-01-01'
    disabled=Repository(settings.model_copy(update={'knowledge_extra_release':''}));disabled._pool=store.repository.pool
    assert disabled.search_lexical('synthetic statutory','India','patent',date(2024,1,1))==[]


def test_proposed_references_keep_subsections_and_do_not_invent_targets():
    from backend.knowledge_models import references
    refs=references('See Section 3(p), Rule 19(2) and Schedule E-I. Section of this text is not a pinpoint.')
    assert 'Section 3(p)' in refs and 'Rule 19(2)' in refs and 'Schedule E-I' in refs
    assert not any('Section of' in ref for ref in refs)


def test_new_official_url_can_belong_to_same_instrument(knowledge_db):
    conn,store=knowledge_db
    _,_,snap=seed(conn)
    doc=conn.execute('select document_id from ipshakti.knowledge_snapshots where id=%s',(snap,)).fetchone()['document_id']
    candidate=SourceCandidate(title='Replacement official snapshot',authority='Test authority',url='https://ipindia.gov.in/new-official.pdf',topic='patent',document_id=doc)
    result=store.register(candidate,uuid4())
    row=conn.execute('select document_id,state,source_id from ipshakti.knowledge_snapshots where id=%s',(result['id'],)).fetchone()
    assert row['document_id']==doc and row['state']=='discovered' and row['source_id'] is None
    assert store.register(candidate,uuid4())['id']==result['id']
    wrong=candidate.model_copy(update={'authority':'Different authority'})
    with pytest.raises(HTTPException):store.register(wrong,uuid4())


def test_revocation_during_generation_withholds_the_answer(knowledge_db):
    from backend.repository import Repository
    from backend.service import ChatService
    from backend.models import ChatRequest,GeneratedAnswer,GeneratedClaim
    conn,store=knowledge_db
    version,_,_=seed(conn,with_chunks=True)
    chunk=conn.execute('select chunk_id from ipshakti.knowledge_versions where id=%s',(version,)).fetchone()['chunk_id']
    settings=Settings(_env_file=None,knowledge_enabled=True,corpus_release='knowledge-test',embedding_revision='knowledge-test',
        database_url='synthetic-unused-connection',groq_api_key='synthetic')
    repository=Repository(settings);repository._pool=store.repository.pool
    generator=Mock()
    def generate(*args,**kwargs):
        store.decide(version,decision('quarantine',0),uuid4())
        return GeneratedAnswer(claims=[GeneratedClaim(text='Synthetic statutory wording is the source text.',
            evidence_ids=[chunk],supporting_quote='Synthetic statutory wording')])
    generator.generate.side_effect=generate;generator.check_support.return_value=True
    embedder=Mock();embedder.encode.return_value=[[1.0]+[0.0]*1023]
    answer=ChatService(settings,repository,embedder,generator).chat(ChatRequest(question='Explain patent statutory wording.'))
    assert answer.status=='abstained' and not answer.claims
    assert 'status changed' in answer.message
