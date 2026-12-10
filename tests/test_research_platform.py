"""Research storage validation, ownership and report safety. DB checks rollback."""
import os
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from backend.research import FindingWrite, NoteWrite, Profile, ResearchStore, TaskWrite, WorkspaceWrite, report_markdown


def test_profile_and_write_bounds():
    assert Profile().facts.intended_use == 'unknown'
    with pytest.raises(ValidationError):
        WorkspaceWrite(title=' ')
    with pytest.raises(ValidationError):
        Profile(facts={'intended_use':'approved'})
    with pytest.raises(ValidationError):
        FindingWrite(turn_id=uuid4(),claim_index=-1)
    with pytest.raises(ValidationError):
        FindingWrite(turn_id=uuid4(),claim_index=0,snapshot={'invented':'claim'})
    with pytest.raises(ValidationError):
        TaskWrite(title='x'*501)


def test_report_retains_sources_uncertainty_and_notes():
    data={'title':'Gulkand research','objective':'Food eligibility','profile':{},'findings':[{'note':'Ask a reviewer','snapshot':{'claim':{'text':'A dated finding'},'evidence':[{'title':'Official source','locator':'Clause 1','url':'https://example.test/source.pdf'}],'limitations':['Not a product approval']}}], 'unresolved':[{'title':'Recipe match','note':'Not established'}],'tasks':[{'title':'Compare preparation','done':False}],'evidence':[],'scope':'Selected sources only.'}
    report=report_markdown(data)
    for expected in ['Gulkand research','A dated finding','https://example.test/source.pdf','Ask a reviewer','Not a product approval','Recipe match: Not established','[ ] Compare preparation','Selected sources only.']:
        assert expected in report


@pytest.fixture
def research_db():
    if os.environ.get('IPShakti_TEST_DATABASE') != '1':
        pytest.skip('Explicit staging database opt-in required.')
    import psycopg
    from psycopg.rows import dict_row
    from dotenv import dotenv_values
    values=dotenv_values(Path(__file__).resolve().parents[1]/'.env.staging')
    assert values.get('APP_ENV')=='staging' and 'raduqtmoskgtedxikbgp' in values.get('SUPABASE_URL','')
    connection=psycopg.connect(values['DATABASE_URL'],sslmode='require',connect_timeout=15,row_factory=dict_row)
    users=[uuid4(),uuid4()]
    try:
        for user in users:
            connection.execute("insert into auth.users(id,aud,role) values(%s,'authenticated','authenticated')",(user,))
        @contextmanager
        def acquire():
            with connection.transaction():
                yield connection
        repository=SimpleNamespace(pool=SimpleNamespace(connection=acquire))
        yield ResearchStore(repository),connection,users
    finally:
        connection.rollback();connection.close()


def test_staging_workspace_profile_membership_and_cross_account_isolation(research_db):
    store,connection,(owner,other)=research_db
    workspace=store.create(owner,WorkspaceWrite(title='Gulkand test',objective='Compare recipe'))
    profile=Profile(name='Gulkand',description='Food research',facts={'intended_use':'food'})
    store.update(owner,workspace['id'],WorkspaceWrite(profile=profile,pinned=True))
    assert store.detail(owner,workspace['id'])['profile']['name']=='Gulkand'
    assert store.listing(other)==[]
    with pytest.raises(HTTPException) as denied:
        store.detail(other,workspace['id'])
    assert denied.value.status_code==404
    conversation=uuid4()
    connection.execute("insert into ipshakti.conversations(id,user_id,title) values(%s,%s,'Owned conversation')",(conversation,owner))
    store.attach(owner,workspace['id'],conversation)
    assert store.detail(owner,workspace['id'])['conversations'][0]['id']==conversation
    foreign=uuid4()
    connection.execute("insert into ipshakti.conversations(id,user_id,title) values(%s,%s,'Foreign conversation')",(foreign,other))
    with pytest.raises(HTTPException):
        store.attach(owner,workspace['id'],foreign)
    task=store.task(owner,workspace['id'],'Compare ingredients')
    assert store.update_task(owner,workspace['id'],task['id'],True)['done']
    with pytest.raises(HTTPException):
        store.update_task(other,workspace['id'],task['id'],False)
    store.delete(owner,workspace['id'])
    assert connection.execute('select id from ipshakti.conversations where id=%s',(conversation,)).fetchone()


def test_staging_findings_are_server_snapshots_not_browser_claims(research_db):
    from psycopg.types.json import Jsonb
    store,connection,(owner,other)=research_db
    workspace=store.create(owner,WorkspaceWrite(title='Finding test'))
    conversation,turn=uuid4(),uuid4()
    connection.execute("insert into ipshakti.conversations(id,user_id,title) values(%s,%s,'Research')",(conversation,owner))
    answer={'status':'answered','request_id':'test','claims':[{'text':'Stored server claim','evidence_ids':['source'],'supporting_quote':'Exact quote'}],'evidence':[{'id':'source','title':'Source','locator':'Clause','url':'https://example.test/source.pdf'}],'limitations':['Independent review remains needed']}
    connection.execute("insert into ipshakti.chat_turns(id,conversation_id,question,jurisdiction,facts,answer,status) values(%s,%s,'Question','India','{}',%s,'complete')",(turn,conversation,Jsonb(answer)))
    request=FindingWrite(turn_id=turn,claim_index=0,workspace_id=workspace['id'])
    saved=store.save(owner,request)
    assert saved['snapshot']['claim']['text']=='Stored server claim'
    assert saved['snapshot']['limitations']==answer['limitations']
    assert store.save(owner,request)['id']==saved['id']
    with pytest.raises(HTTPException):
        store.save(other,FindingWrite(turn_id=turn,claim_index=0))
    with pytest.raises(HTTPException):
        store.note(other,saved['id'],NoteWrite(note='Forbidden'))
    assert store.note(owner,saved['id'],NoteWrite(note='My annotation'))['note']=='My annotation'
    store.delete(owner,workspace['id'])
    assert store.findings(owner)[0]['workspace_id'] is None


def test_private_routes_require_a_signed_in_account():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.research import research_router
    app=FastAPI()
    app.include_router(research_router(SimpleNamespace()))
    with TestClient(app) as client:
        for path in ['/api/research/workspaces','/api/research/findings','/api/research/sources/example']:
            assert client.get(path).status_code==401


def test_staging_source_library_uses_the_existing_eligibility_policy(research_db):
    from backend.config import Settings
    from dotenv import dotenv_values
    store,connection,_=research_db
    values=dotenv_values(Path(__file__).resolve().parents[1]/'.env.staging')
    settings=Settings(_env_file=None,**{key.lower():value for key,value in values.items() if value is not None})
    store.repository.settings=settings
    store.repository.releases=lambda:[settings.corpus_release]+([settings.knowledge_extra_release] if settings.knowledge_enabled and settings.knowledge_extra_release else [])
    source=connection.execute("select source_id from ipshakti.chunks where release=any(%s) limit 1",(store.repository.releases(),)).fetchone()
    assert source
    rows=store.source(source['source_id'])
    assert rows and all(row['text'] and row['title'] and row['url'] for row in rows)
    assert store.source('unknown-source')==[]
