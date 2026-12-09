from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4
import pytest
from fastapi import FastAPI,HTTPException
from fastapi.testclient import TestClient
from backend.config import Settings
from backend.auth import AuthUser,require_user
from backend.speech_jobs import SpeechJobs,spoken_text,speech_segments,speech_job_router


def fixture_jobs(**options):
    answer={'status':'answered','language':'en','request_id':'answer-version','message':'Do not read this introduction.',
        'claims':[{'text':'Traditional knowledge needs careful consideration. ' * 5}],
        'limitations':['Do not read limitations.'],'disclaimer':'Do not read disclaimer.'}
    store=Mock();store.speech_answer.return_value=answer
    service=SimpleNamespace(settings=Settings(_env_file=None),speak=Mock(return_value={'audio':'AAAA','format':'wav'}))
    return SpeechJobs(store,service,**options),store,service


def test_speech_uses_only_server_answer_paragraphs_and_exact_answer_version():
    jobs,store,service=fixture_jobs();owner,turn=uuid4(),uuid4()
    job=jobs.create(owner,turn,'answer-version');store.speech_answer.assert_called_once_with(owner,turn)
    assert 'introduction' not in ' '.join(job['segments'])
    assert all(len(segment)<=190 for segment in job['segments'])
    with pytest.raises(HTTPException) as error:jobs.create(owner,turn,'stale-version')
    assert error.value.status_code==409
    service.speak.assert_not_called()


def test_capability_scope_cache_cancel_and_expiry_are_bounded():
    clock=[0];jobs,_,service=fixture_jobs(clock=lambda:clock[0],ttl=10,max_audio_bytes=4)
    job=jobs.create(uuid4(),uuid4())
    with pytest.raises(HTTPException):jobs.segment(job['id'],'wrong-token',0)
    first=jobs.segment(job['id'],job['token'],0)
    assert jobs.segment(job['id'],job['token'],0)==first and service.speak.call_count==1
    jobs.segment(job['id'],job['token'],1)
    assert jobs.bytes<=4
    jobs.cancel(job['id'],job['token']);assert jobs.bytes==0
    with pytest.raises(HTTPException):jobs.segment(job['id'],job['token'],0)
    job=jobs.create(uuid4(),uuid4());clock[0]=11
    with pytest.raises(HTTPException):jobs.segment(job['id'],job['token'],0)
    assert not jobs.jobs


def test_job_count_and_text_size_are_bounded():
    jobs,_,_=fixture_jobs(max_jobs=2)
    first=jobs.create(uuid4(),uuid4())
    jobs.create(uuid4(),uuid4());jobs.create(uuid4(),uuid4())
    assert len(jobs.jobs)==2
    with pytest.raises(HTTPException):jobs.segment(first['id'],first['token'],0)
    with pytest.raises(HTTPException):speech_segments('x'*191)


def test_withheld_and_native_answers_never_enter_english_speech():
    for answer in ({'status':'abstained','claims':[{'text':'Unsafe'}]}, {'status':'answered','language':'hi','claims':[{'text':'Hindi'}]}):
        with pytest.raises(HTTPException):spoken_text(answer)
    assert spoken_text({'status':'answered','claims':[],'message':'Hello there.','routing':{'dialogue':{'kind':'general'}}})=='Hello there.'


def test_speech_job_authentication_is_once_and_text_injection_is_rejected():
    jobs,store,service=fixture_jobs();owner=uuid4();auth_calls=[]
    def auth():auth_calls.append(1);return AuthUser(id=owner)
    app=FastAPI();app.include_router(speech_job_router(Settings(_env_file=None),jobs));app.dependency_overrides[require_user]=auth
    with TestClient(app) as client:
        assert client.post('/api/media/speech-jobs',json={'turn_id':str(uuid4()),'text':'Injected'}).status_code==422
        auth_calls.clear()
        response=client.post('/api/media/speech-jobs',json={'turn_id':str(uuid4()),'answer_request_id':'answer-version'})
        assert response.status_code==200;job=response.json();assert len(auth_calls)==1
        assert client.post(f"/api/media/speech-jobs/{job['id']}/0").status_code==404
        headers={'X-Speech-Token':job['token']}
        assert client.post(f"/api/media/speech-jobs/{job['id']}/0",headers=headers).status_code==200
        assert client.post(f"/api/media/speech-jobs/{job['id']}/1",headers=headers).status_code==200
        assert len(auth_calls)==1
        assert client.delete(f"/api/media/speech-jobs/{job['id']}",headers=headers).status_code==204


def test_failed_owner_check_cannot_create_a_speech_capability():
    jobs,store,_=fixture_jobs();store.speech_answer.side_effect=HTTPException(404,'Not found')
    with pytest.raises(HTTPException):jobs.create(uuid4(),uuid4())
    assert not jobs.jobs


def test_single_paragraph_is_selected_from_owned_server_answer():
    jobs,store,_=fixture_jobs();store.speech_answer.return_value['claims']=[{'text':'First paragraph.'},{'text':'Second paragraph.'}]
    job=jobs.create(uuid4(),uuid4(),'answer-version',1)
    assert job['segments']==['Second paragraph.']
    with pytest.raises(HTTPException):jobs.create(uuid4(),uuid4(),'answer-version',2)


def test_revoked_sources_cannot_be_narrated_as_a_saved_legal_answer():
    validator=Mock(return_value=False);jobs,store,service=fixture_jobs(validator=validator)
    store.speech_answer.return_value['claims']=[{'text':'Historical legal explanation.','evidence_ids':['revoked']}]
    with pytest.raises(HTTPException) as error:jobs.create(uuid4(),uuid4())
    assert error.value.status_code==409;validator.assert_called_once_with({'revoked'},None)
    service.speak.assert_not_called();assert not jobs.jobs
