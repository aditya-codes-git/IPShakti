"""Real PostgreSQL persistence/isolation checks use an explicit opt-in and rollback all test data."""
import os
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from backend.auth import AuthUser, require_user
from backend.config import Settings
from backend.conversations import ChatStore, CreateConversation, SavedTurnRequest, conversation_router
from backend.models import ChatResponse, Classification


@pytest.fixture
def db_store():
    if os.environ.get('IPShakti_TEST_DATABASE') != '1':
        pytest.skip('Set IPShakti_TEST_DATABASE=1 for rollback-only database checks.')
    import psycopg
    from psycopg.rows import dict_row
    # Explicit database-test opt-in must never target the production .env.
    from pathlib import Path
    settings = Settings(_env_file=os.environ.get('IPShakti_TEST_ENV_FILE', Path(__file__).resolve().parents[1]/'.env.staging'))
    if settings.app_env != 'staging':
        pytest.fail('Database regression checks require isolated staging settings.')
    conn = psycopg.connect(settings.database_url, sslmode='require', connect_timeout=12, row_factory=dict_row)
    users = [uuid4(), uuid4()]
    try:
        for user in users:
            conn.execute("insert into auth.users(id,aud,role) values (%s,'authenticated','authenticated')", (user,))

        @contextmanager
        def connection():
            with conn.transaction():
                yield conn

        yield ChatStore(SimpleNamespace(pool=SimpleNamespace(connection=connection))), conn, users
    finally:
        conn.rollback(); conn.close()


def test_adaptive_reply_is_saved_reopened_and_owner_isolated(db_store):
    from backend.models import ClarificationQuestion
    from backend.clarifications import resolve_reply
    store,_,users=db_store
    owner,stranger=users
    conversation_id=uuid4();parent_id=uuid4()
    root=CreateConversation(conversation_id=conversation_id,id=parent_id,
        question='Which category does my Ayurvedic product fall under?')
    store.create(owner,root)
    attempt,_=store.start(owner,conversation_id,root)
    question=ClarificationQuestion(id='type',question='What kind of product is it?',options=['A drink','A cream'])
    store.finish(owner,conversation_id,parent_id,attempt,
        {'status':'clarification','language':'en','clarification_questions':[question.model_dump()]},.1)
    child=SavedTurnRequest(id=uuid4(),question='Product details supplied: A drink.',
        clarification_reply={'turn_id':parent_id,'answers':[{'question_id':'type','answer':'A drink'}]})
    attempt,_=store.start(owner,conversation_id,child)
    rows=store.context_rows(owner,conversation_id,child)
    resolved,parent=resolve_reply(child,rows)
    assert parent['id']==parent_id and 'A drink' in resolved.question
    store.finish(owner,conversation_id,child.id,attempt,{'status':'answered','context':{}},.1)
    reopened=store.get(owner,conversation_id)['turns'][-1]
    assert reopened['label'] is None
    assert reopened['clarification_reply']['answers'][0]['answer']=='A drink'
    with pytest.raises(HTTPException) as error:store.get(stranger,conversation_id)
    assert error.value.status_code==404


def test_gulkand_details_resume_the_owned_original_after_database_roundtrip(db_store):
    from backend.dialogue import respond
    from backend.models import ProductFacts
    from tests.test_product_clarification_context import products,pending_product,product_reply
    from tests.test_dialogue import service,decision
    store,_,users=db_store;owner,stranger=users
    pending=pending_product(products()[0]);conversation_id=uuid4()
    first=CreateConversation(conversation_id=conversation_id,id=pending['id'],question=pending['question'])
    store.create(owner,first);attempt,_=store.start(owner,conversation_id,first)
    store.finish(owner,conversation_id,first.id,attempt,pending['answer'],.1)
    request=SavedTurnRequest(id=uuid4(),**product_reply(pending).model_dump(mode='python'))
    attempt,_=store.start(owner,conversation_id,request)
    rows=store.context_rows(owner,conversation_id,request)
    pipeline=service(decision('legal','h0','Define patent or proprietary medicine.',''),rows[0])
    answer,payload,_=respond(pipeline,request,rows)
    assert pending['question'] in payload.question
    assert payload.facts==ProductFacts(intended_use='food',therapeutic_claims='no')
    store.finish(owner,conversation_id,request.id,attempt,answer.model_dump(mode='json'),.1)
    reopened=store.get(owner,conversation_id)['turns'][-1]
    assert reopened['answer']['context']['clarification']['original_question']==pending['question']
    assert reopened['clarification_reply']['turn_id']==str(first.id)
    with pytest.raises(HTTPException) as error:store.get(stranger,conversation_id)
    assert error.value.status_code==404


def request():
    return CreateConversation(conversation_id=uuid4(), id=uuid4(), question='What does Section 3(p) say about traditional knowledge?')


def response():
    return ChatResponse(status='answered', message='Source-backed explanation.', jurisdiction='India',
                        classification=Classification(category='Not yet classified', rationale='General explanation'),
                        corpus_release='test-release', request_id='saved-response')


def test_missing_auth_blocks_all_history_routes():
    store = Mock()
    app = FastAPI(); app.include_router(conversation_router(store, Mock(), Settings(_env_file=None)))
    with TestClient(app) as client:
        path = '/api/conversations/' + str(uuid4())
        for method, url in [('get','/api/conversations'),('post','/api/conversations'),('delete','/api/conversations'),
                            ('get','/api/conversations/export'),('get',path),('delete',path),('post',path+'/turns')]:
            assert getattr(client, method)(url).status_code == 401
    assert not store.mock_calls


def test_create_is_atomic_idempotent_and_private(db_store):
    store, _, (owner, stranger) = db_store
    payload = request(); row, created = store.create(owner, payload)
    assert created and row['id'] == payload.conversation_id
    assert store.get(owner, payload.conversation_id)['turns'][0]['question'] == payload.question
    assert store.list(stranger)['conversations'] == []
    assert store.create(owner, payload)[1] is False
    assert len(store.get(owner, payload.conversation_id)['turns']) == 1
    for action in [lambda: store.get(stranger, payload.conversation_id), lambda: store.create(stranger, payload),
                   lambda: store.delete(stranger, payload.conversation_id), lambda: store.start(stranger, payload.conversation_id, payload)]:
        with pytest.raises(HTTPException) as exc: action()
        assert exc.value.status_code == 404


def test_saved_answer_roundtrip_and_duplicate_cache(db_store):
    store, _, (owner, _) = db_store
    payload = request(); store.create(owner, payload)
    attempt, cached = store.start(owner, payload.conversation_id, payload)
    assert cached is None
    with pytest.raises(HTTPException) as exc: store.start(owner, payload.conversation_id, payload)
    assert exc.value.status_code == 409
    body = response().model_dump(mode='json')
    store.finish(owner, payload.conversation_id, payload.id, attempt, body, 1.2)
    saved = store.get(owner, payload.conversation_id)['turns'][0]
    assert saved['answer'] == body and saved['seconds'] == 1.2
    assert store.start(owner, payload.conversation_id, payload) == (None, body)


def test_saved_turn_cache_is_invalidated_when_retrieval_policy_changes(db_store):
    store, _, (owner, _) = db_store
    payload = request(); store.create(owner, payload)
    attempt, _ = store.start(owner, payload.conversation_id, payload)
    body = response().model_dump(mode='json')
    store.finish(owner, payload.conversation_id, payload.id, attempt, body, 1)
    store.repository.settings = Settings(_env_file=None, retrieval_policy='issues_v1')
    new_attempt, cached = store.start(owner, payload.conversation_id, payload)
    assert new_attempt and cached is None


def test_followup_context_is_private_scoped_and_excludes_future_turns(db_store):
    store, _, (owner, stranger) = db_store
    root = request(); store.create(owner, root)
    attempt, _ = store.start(owner, root.conversation_id, root)
    store.finish(owner, root.conversation_id, root.id, attempt, response().model_dump(mode='json'), .1)
    followup = SavedTurnRequest(id=uuid4(), question='so now?')
    attempt, _ = store.start(owner, root.conversation_id, followup)
    assert store.followup_context(owner, root.conversation_id, followup)['id'] == root.id
    with pytest.raises(HTTPException):
        store.followup_context(stranger, root.conversation_id, followup)
    assert store.followup_context(owner, root.conversation_id, followup.model_copy(update={'jurisdiction':'International'})) is None
    from datetime import date
    assert store.followup_context(owner, root.conversation_id, followup.model_copy(update={'legal_as_of':date(2025,1,1)})) is None
    store.finish(owner, root.conversation_id, followup.id, attempt, response().model_dump(mode='json'), .1)
    later = SavedTurnRequest(id=uuid4(), question='Explain Ayurveda Aahara labelling rules.')
    later_attempt, _ = store.start(owner, root.conversation_id, later)
    assert store.followup_context(owner, root.conversation_id, followup)['id'] == root.id
    store.finish(owner, root.conversation_id, later.id, later_attempt, response().model_dump(mode='json'), .1)
    retry, cached = store.start(owner, root.conversation_id, followup)
    assert retry and cached is None


def test_followup_api_retrieves_again_without_repeating_the_user_message(db_store):
    store, _, (owner, _) = db_store
    root = request(); store.create(owner, root)
    attempt, _ = store.start(owner, root.conversation_id, root)
    store.finish(owner, root.conversation_id, root.id, attempt, response().model_dump(mode='json'), .1)
    pipeline = Mock(); pipeline.chat.return_value = response()
    app = FastAPI(); app.include_router(conversation_router(store,pipeline,Settings(_env_file=None)))
    app.dependency_overrides[require_user] = lambda:AuthUser(id=owner)
    followup = SavedTurnRequest(id=uuid4(),question='so now?')
    with TestClient(app) as client:
        result = client.post(f'/api/conversations/{root.conversation_id}/turns',json=followup.model_dump(mode='json'))
        assert result.status_code == 200 and result.json()['routing']['followup_policy'] == 'conversation_v3'
        assert root.question in pipeline.chat.call_args.args[0].question
        assert store.get(owner, root.conversation_id)['turns'][-1]['question'] == 'so now?'
        empty = CreateConversation(conversation_id=uuid4(),id=uuid4(),question='so now?')
        store.create(owner,empty)
        unresolved = client.post(f'/api/conversations/{empty.conversation_id}/turns',json=empty.model_dump(mode='json',exclude={'conversation_id'}))
        assert unresolved.json()['routing']['followup_status'] == 'needs_reference'
        assert pipeline.chat.call_count == 1


def test_clarification_updates_existing_turn_and_keeps_order(db_store):
    store, _, (owner, _) = db_store
    payload = request(); store.create(owner, payload)
    attempt, _ = store.start(owner, payload.conversation_id, payload)
    body = response().model_copy(update={'status':'clarification'}).model_dump(mode='json')
    store.finish(owner, payload.conversation_id, payload.id, attempt, body, .2)
    revised = payload.model_copy(update={'facts': payload.facts.model_copy(update={'intended_use':'medicine'})})
    second, cached = store.start(owner, payload.conversation_id, revised)
    assert second != attempt and cached is None
    store.finish(owner, payload.conversation_id, payload.id, second, response().model_dump(mode='json'), .3)
    followup = SavedTurnRequest(id=uuid4(), question='Explain traditional knowledge exclusions')
    third, _ = store.start(owner, payload.conversation_id, followup)
    store.finish(owner, payload.conversation_id, followup.id, third, response().model_dump(mode='json'), .4)
    turns = store.get(owner, payload.conversation_id)['turns']
    assert [t['id'] for t in turns] == [payload.id, followup.id]
    assert turns[0]['facts']['intended_use'] == 'medicine'


def test_retry_failure_stale_attempt_and_other_owner_finish(db_store):
    store, _, (owner, stranger) = db_store
    payload = request(); store.create(owner, payload)
    old, _ = store.start(owner, payload.conversation_id, payload)
    store.finish(owner, payload.conversation_id, payload.id, old, None, .2, 'Interrupted')
    new, _ = store.start(owner, payload.conversation_id, payload)
    body = response().model_dump(mode='json')
    store.finish(stranger, payload.conversation_id, payload.id, new, body, .2)
    store.finish(owner, payload.conversation_id, payload.id, old, body, .2)
    assert store.get(owner, payload.conversation_id)['turns'][0]['answer'] is None
    store.finish(owner, payload.conversation_id, payload.id, new, body, .2)
    assert store.get(owner, payload.conversation_id)['turns'][0]['answer'] == body


def test_title_success_failure_and_delete_cascade(db_store):
    store, conn, (owner, _) = db_store
    payload = request(); store.create(owner, payload)
    generator = Mock(); generator._request_nvidia.return_value = {'candidates':[{'content':{'parts':[{'text':'{"title":"Traditional Knowledge Patent Rules"}'}]}}]}
    store.title(owner, payload.conversation_id, payload.question, generator)
    assert store.get(owner, payload.conversation_id)['title'] == 'Traditional Knowledge Patent Rules'
    assert store.get(owner, payload.conversation_id)['title_status'] == 'ready'
    other = request(); store.create(owner, other)
    generator._request_nvidia.side_effect = TimeoutError('private provider detail')
    store.title(owner, other.conversation_id, other.question, generator)
    assert store.get(owner, other.conversation_id)['title_status'] == 'fallback'
    assert 'private provider' not in store.get(owner, other.conversation_id)['title']
    store.delete(owner, payload.conversation_id)
    assert conn.execute('select count(*) as n from ipshakti.chat_turns where conversation_id=%s', (payload.conversation_id,)).fetchone()['n'] == 0


def test_history_api_returns_only_verified_server_answers(db_store, monkeypatch):
    store, _, (owner, stranger) = db_store
    monkeypatch.setattr(store, 'title', Mock())
    pipeline = Mock(); pipeline.chat.return_value = response()
    app = FastAPI(); app.include_router(conversation_router(store, pipeline, Settings(_env_file=None)))
    app.dependency_overrides[require_user] = lambda: AuthUser(id=owner)
    payload = request(); base = '/api/conversations'
    with TestClient(app) as client:
        assert client.post(base, json=payload.model_dump(mode='json')).status_code == 201
        assert client.post(base, json=payload.model_dump(mode='json')).status_code == 201
        assert store.title.call_count == 1
        body = payload.model_dump(mode='json', exclude={'conversation_id'})
        path = base+'/'+str(payload.conversation_id)
        assert client.post(path+'/turns', json={**body,'answer':{'fake':True}}).status_code == 422
        assert client.post(path+'/turns', json=body).json()['request_id'] == 'saved-response'
        assert client.post(path+'/turns', json=body).json()['request_id'] == 'saved-response'
        assert pipeline.chat.call_count == 1
        saved = client.get(path)
        assert saved.json()['turns'][0]['answer']['request_id'] == 'saved-response'
        assert saved.headers['cache-control'] == 'private, no-store'
        app.dependency_overrides[require_user] = lambda: AuthUser(id=stranger)
        assert client.get(path).status_code == 404
        assert client.delete(path).status_code == 404


def test_rls_still_isolates_when_read_grants_are_temporarily_added(db_store):
    store, conn, (owner, stranger) = db_store
    payload = request(); store.create(owner, payload)
    # All grants and session changes below are inside this test's rolled-back transaction.
    conn.execute('grant usage on schema ipshakti to authenticated')
    conn.execute('grant select on ipshakti.conversations,ipshakti.chat_turns to authenticated')
    conn.execute('set local role authenticated')
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)", (str(stranger),))
    assert conn.execute('select count(*) as n from ipshakti.conversations').fetchone()['n'] == 0
    assert conn.execute('select count(*) as n from ipshakti.chat_turns').fetchone()['n'] == 0
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)", (str(owner),))
    assert conn.execute('select count(*) as n from ipshakti.conversations').fetchone()['n'] == 1
    assert conn.execute('select count(*) as n from ipshakti.chat_turns').fetchone()['n'] == 1
    conn.execute('reset role')


def test_export_is_owned_complete_and_json_safe(db_store):
    import json
    store, _, (owner, stranger) = db_store
    first = request(); store.create(owner, first)
    second = request(); store.create(owner, second)
    hidden = request(); store.create(stranger, hidden)
    attempt, _ = store.start(owner, first.conversation_id, first)
    saved = response().model_copy(update={'message': 'Quotes " and Unicode: औषधी'}).model_dump(mode='json')
    store.finish(owner, first.conversation_id, first.id, attempt, saved, 1.0)
    following = SavedTurnRequest(id=uuid4(), question='Follow up with source details')
    attempt, _ = store.start(owner, first.conversation_id, following)
    store.finish(owner, first.conversation_id, following.id, attempt, response().model_dump(mode='json'), .5)
    exported = json.loads(''.join(store.export(owner)))
    assert exported['version'] == 1
    assert {chat['id'] for chat in exported['conversations']} == {str(first.conversation_id), str(second.conversation_id)}
    chat = next(chat for chat in exported['conversations'] if chat['id'] == str(first.conversation_id))
    assert [turn['id'] for turn in chat['turns']] == [str(first.id), str(following.id)]
    assert chat['turns'][0]['answer'] == saved
    assert str(hidden.conversation_id) not in json.dumps(exported)
    assert json.loads(''.join(store.export(uuid4())))['conversations'] == []


def test_clear_history_only_deletes_owner_and_cascades(db_store):
    store, conn, (owner, stranger) = db_store
    owned = request(); other = request()
    store.create(owner, owned); store.create(stranger, other)
    assert store.clear(owner) == {'deleted': 1}
    assert store.list(owner)['conversations'] == []
    assert len(store.list(stranger)['conversations']) == 1
    assert conn.execute('select count(*) as n from ipshakti.chat_turns where conversation_id=%s', (owned.conversation_id,)).fetchone()['n'] == 0


def test_data_control_routes_require_confirmation_and_remain_private(db_store, monkeypatch):
    store, _, (owner, stranger) = db_store
    monkeypatch.setattr(store, 'title', Mock())
    owned = request(); other = request()
    store.create(owner, owned); store.create(stranger, other)
    app = FastAPI(); app.include_router(conversation_router(store, Mock(), Settings(_env_file=None)))
    app.dependency_overrides[require_user] = lambda: AuthUser(id=owner)
    with TestClient(app) as client:
        base = '/api/conversations'
        exported = client.get(base+'/export')
        assert exported.status_code == 200
        assert exported.headers['cache-control'] == 'private, no-store'
        assert 'attachment' in exported.headers['content-disposition']
        assert [chat['id'] for chat in exported.json()['conversations']] == [str(owned.conversation_id)]
        for body in [{}, {'confirmation':'delete'}, {'confirmation':'DELETE ALL CHATS','user_id':str(stranger)}]:
            assert client.request('DELETE',base,json=body).status_code == 422
        assert len(store.list(owner)['conversations']) == 1
        assert client.request('DELETE',base,json={'confirmation':'DELETE ALL CHATS'}).json() == {'deleted':1}
        assert len(store.list(stranger)['conversations']) == 1


def test_saved_language_roundtrip_and_language_change_invalidates_cache(db_store):
    store, _, (owner, _) = db_store
    payload = request().model_copy(update={'language':'mr'})
    store.create(owner, payload)
    assert store.get(owner, payload.conversation_id)['turns'][0]['language'] == 'mr'
    attempt, _ = store.start(owner, payload.conversation_id, payload)
    store.finish(owner, payload.conversation_id, payload.id, attempt, response().model_dump(mode='json'), .1)
    changed = payload.model_copy(update={'language':'hi'})
    attempt, cached = store.start(owner, payload.conversation_id, changed)
    assert attempt is not None and cached is None
    assert store.get(owner, payload.conversation_id)['turns'][0]['language'] == 'hi'


def test_search_rename_and_pin_are_owned_and_override_generated_titles(db_store):
    from backend.conversations import UpdateConversation
    store,conn,(owner,stranger)=db_store
    first=request();second=request();hidden=request()
    store.create(owner,first);store.create(owner,second);store.create(stranger,hidden)
    updated=store.update(owner,first.conversation_id,UpdateConversation(title='Ayurveda label checklist',pinned=True))
    assert updated['title_status']=='ready' and updated['pinned_at'] is not None
    assert store.list(owner)['conversations'][0]['id']==first.conversation_id
    assert [row['id'] for row in store.list(owner,query='LABEL')['conversations']]==[first.conversation_id]
    assert store.list(owner,query='%')['conversations']==[]  # Search is literal, not SQL wildcard syntax.
    with pytest.raises(HTTPException):store.update(stranger,first.conversation_id,UpdateConversation(title='Stolen'))
    assert store.get(owner,first.conversation_id)['pinned_at'] is not None
    store.update(owner,first.conversation_id,UpdateConversation(pinned=False))
    assert store.get(owner,first.conversation_id)['pinned_at'] is None
    # Late title generation cannot overwrite a user-chosen title.
    assert conn.execute("update ipshakti.conversations set title='Auto title' where id=%s and title_status='pending'",(first.conversation_id,)).rowcount==0


def test_short_conversational_replies_roundtrip_in_storage(db_store):
    store,_,(owner,_)=db_store
    payload=request().model_copy(update={'question':'why'})
    store.create(owner,payload)
    attempt,_=store.start(owner,payload.conversation_id,payload)
    store.finish(owner,payload.conversation_id,payload.id,attempt,response().model_dump(mode='json'),.1)
    assert store.get(owner,payload.conversation_id)['turns'][0]['question']=='why'


def test_speech_answer_query_is_owned_and_requires_a_completed_turn(db_store):
    store,_,(owner,stranger)=db_store;payload=request();store.create(owner,payload)
    with pytest.raises(HTTPException):store.speech_answer(owner,payload.id)
    attempt,_=store.start(owner,payload.conversation_id,payload)
    store.finish(owner,payload.conversation_id,payload.id,attempt,response().model_dump(mode='json'),.1)
    assert store.speech_answer(owner,payload.id)['request_id']=='saved-response'
    with pytest.raises(HTTPException):store.speech_answer(stranger,payload.id)


def test_cached_answer_rechecks_revocation_even_when_source_release_is_unchanged(db_store):
    from backend.conversation_context import CONTEXT_VERSION,ANSWER_VERSION
    store,_,(owner,_)=db_store
    store.repository.settings=SimpleNamespace(knowledge_enabled=True,retrieval_policy='baseline',corpus_release='test-release')
    store.repository.evidence_still_eligible=Mock(return_value=False)
    payload=request();store.create(owner,payload);attempt,_=store.start(owner,payload.conversation_id,payload)
    body=response().model_dump(mode='json');body['context']={'version':CONTEXT_VERSION,'answer_version':ANSWER_VERSION}
    body['claims']=[{'text':'An earlier checked rule.','evidence_ids':['revoked'],'supporting_quote':'An earlier checked source passage.'}]
    store.finish(owner,payload.conversation_id,payload.id,attempt,body,.1)
    retry,cached=store.start(owner,payload.conversation_id,payload)
    assert retry is not None and cached is None
    args,kwargs=store.repository.evidence_still_eligible.call_args
    assert args==({'revoked'},None)
    assert kwargs['connection'] is not None


def test_progress_stream_only_emits_stage_names_then_final_server_answer(db_store,monkeypatch):
    import json
    from backend.telemetry import stage
    store,_,(owner,stranger)=db_store
    root=request();store.create(owner,root)
    def chat(_):
        with stage('retrieval'):pass
        with stage('support_verification'):pass
        return response()
    pipeline=Mock();pipeline.chat.side_effect=chat
    app=FastAPI();app.include_router(conversation_router(store,pipeline,Settings(_env_file=None)))
    app.dependency_overrides[require_user]=lambda:AuthUser(id=owner)
    body=root.model_dump(mode='json',exclude={'conversation_id'})
    with TestClient(app) as client:
        result=client.post(f'/api/conversations/{root.conversation_id}/turns?stream=true',json=body)
        assert result.status_code==200 and result.headers['content-type'].startswith('application/x-ndjson')
        events=[json.loads(line) for line in result.text.splitlines()]
        assert events[-1]['type']=='answer' and events[-1]['answer']['request_id']=='saved-response'
        progress=[event for event in events if event['type']=='progress']
        assert {event['stage'] for event in progress}>={'retrieving','verifying','saving'}
        assert all(set(event)=={'type','stage'} for event in progress)
        app.dependency_overrides[require_user]=lambda:AuthUser(id=stranger)
        assert client.post(f'/api/conversations/{root.conversation_id}/turns?stream=true',json=body).status_code==404


def test_old_answer_contract_and_changed_source_release_invalidate_cache(db_store):
    from backend.conversation_context import CONTEXT_VERSION, ANSWER_VERSION
    store, _, (owner, _) = db_store
    store.repository.settings = SimpleNamespace(retrieval_policy='baseline',corpus_release='test-release')
    payload=request(); store.create(owner,payload)
    attempt,_=store.start(owner,payload.conversation_id,payload)
    store.finish(owner,payload.conversation_id,payload.id,attempt,response().model_dump(mode='json'),.1)
    attempt,cached=store.start(owner,payload.conversation_id,payload)
    assert attempt is not None and cached is None

    current=response().model_dump(mode='json')
    current['context']={'version':CONTEXT_VERSION,'answer_version':ANSWER_VERSION}
    store.finish(owner,payload.conversation_id,payload.id,attempt,current,.1)
    assert store.start(owner,payload.conversation_id,payload)==(None,current)
    store.repository.settings.corpus_release='new-release'
    attempt,cached=store.start(owner,payload.conversation_id,payload)
    assert attempt is not None and cached is None


def test_authenticity_followup_keeps_root_and_explains_verification_limits(db_store):
    store,_,(owner,_)=db_store
    root=request().model_copy(update={'question':'What labelling restrictions apply to Ayurveda Aahara?'})
    store.create(owner,root)
    pipeline=Mock()
    app=FastAPI(); app.include_router(conversation_router(store,pipeline,Settings(_env_file=None)))
    app.dependency_overrides[require_user]=lambda:AuthUser(id=owner)
    turn=SavedTurnRequest(id=uuid4(),question='how does that tell the authenticity?')
    with TestClient(app) as client:
        result=client.post(f'/api/conversations/{root.conversation_id}/turns',json=turn.model_dump(mode='json'))
        assert result.status_code==200
        body=result.json()
        assert body['routing']['followup_status']=='authenticity_ambiguous'
        assert body['context']['root_turn_id']==str(root.id)
        assert 'official sources' in body['message'] and 'outside the checked' not in body['message']
        pipeline.chat.assert_not_called()


def test_legal_date_is_saved_exported_and_invalidates_cached_answers(db_store):
    import json
    from datetime import date
    store,_,(owner,_) = db_store
    payload=request().model_copy(update={'legal_as_of':date(2024,1,1)})
    store.create(owner,payload)
    assert store.get(owner,payload.conversation_id)['turns'][0]['legal_as_of']==date(2024,1,1)
    attempt,_=store.start(owner,payload.conversation_id,payload)
    store.finish(owner,payload.conversation_id,payload.id,attempt,response().model_dump(mode='json'),.1)
    exported=json.loads(''.join(store.export(owner)))
    assert exported['conversations'][0]['turns'][0]['legal_as_of']=='2024-01-01'
    changed=payload.model_copy(update={'legal_as_of':date(2020,1,1)})
    attempt,cached=store.start(owner,payload.conversation_id,changed)
    assert attempt is not None and cached is None


def test_confirmed_review_roundtrip_cache_export_and_owner_boundary(db_store):
    import json
    from backend.models import ConfirmedLabel, LabelReview, LabelFinding
    store, _, (owner, stranger) = db_store
    label=ConfirmedLabel(product_name='Demo drink',label_text='Food product. Cures diabetes.',claims=['Cures diabetes.'],confirmed=True)
    payload=request().model_copy(update={'input_type':'label','label':label})
    store.create(owner,payload)
    attempt,_=store.start(owner,payload.conversation_id,payload)
    body=response().model_copy(update={'review':LabelReview(product_name='Demo drink',scope='Selected rules only',findings=[LabelFinding(observation='Confirmed text',status='not_checked',explanation='No compliance decision')])}).model_dump(mode='json')
    store.finish(owner,payload.conversation_id,payload.id,attempt,body,.5)
    saved=store.get(owner,payload.conversation_id)['turns'][0]
    assert saved['input_type']=='label' and saved['label']==label.model_dump() and saved['answer']==body
    exported=json.loads(''.join(store.export(owner)))['conversations'][0]['turns'][0]
    assert exported['label']['confirmed'] is True and 'image' not in exported['label']
    with pytest.raises(HTTPException):store.get(stranger,payload.conversation_id)
    assert store.start(owner,payload.conversation_id,payload)==(None,body)
    changed=payload.model_copy(update={'label':label.model_copy(update={'label_text':'Food product with corrected wording.'})})
    attempt,cached=store.start(owner,payload.conversation_id,changed)
    assert attempt is not None and cached is None
