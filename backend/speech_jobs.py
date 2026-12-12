"""Short-lived speech capabilities for server-owned answers. No persistent audio storage."""
import hashlib
import hmac
import re
import secrets
from collections import OrderedDict
from threading import RLock
from time import monotonic
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from .auth import AuthUser, require_user


def spoken_text(answer,claim_index=None):
    if answer.get('status')!='answered' or answer.get('language','en')!='en':
        raise HTTPException(422,'Only completed English answers can be read aloud.')
    claims=answer.get('claims',[])
    if claim_index is not None:
        if claim_index<0 or claim_index>=len(claims):raise HTTPException(404,'Answer paragraph not found.')
        claims=[claims[claim_index]]
    text=' '.join(claim['text'] for claim in claims)
    if not text and answer.get('routing',{}).get('dialogue',{}).get('kind') in ('general','verification','research_status'):
        text=answer.get('message','')
    text=re.sub(r'https?://\S+','',text)
    text=' '.join(text.split())
    if not text or len(text)>16000:raise HTTPException(422,'This answer has no readable English paragraphs.')
    return text


def speech_segments(text,maximum=190):
    segments=[];current=''
    for word in text.split():
        if len(word)>maximum:
            raise HTTPException(422,'A word in this answer is too long for speech. Use the text answer.')
        if current and len(current)+len(word)+1>maximum:
            segments.append(current);current=''
        current+=((' ' if current else '')+word)
        if len(current)>=100 and re.search(r'[.!?][”"\']?$',current):
            segments.append(current);current=''
    if current:segments.append(current)
    return segments


class SpeechJobs:
    def __init__(self,store,service,clock=monotonic,ttl=900,max_jobs=32,max_audio_bytes=8*1024*1024,validator=None):
        self.store=store;self.service=service;self.clock=clock;self.ttl=ttl;self.max_jobs=max_jobs
        self.max_audio_bytes=max_audio_bytes;self.jobs=OrderedDict();self.audio=OrderedDict();self.bytes=0;self.lock=RLock()
        self.validator=validator

    def _remove(self,job_id):
        self.jobs.pop(job_id,None)
        for key in list(self.audio):
            if key[0]==job_id:
                self.bytes-=len(self.audio.pop(key)['audio'])

    def _expire(self):
        for job_id,job in list(self.jobs.items()):
            if job['expires']<=self.clock():self._remove(job_id)

    def create(self,user_id,turn_id,answer_request_id=None,claim_index=None):
        # The client supplies an ID, never arbitrary text or an answer body.
        answer=self.store.speech_answer(user_id,turn_id)
        if answer_request_id and answer.get('request_id')!=answer_request_id:
            raise HTTPException(409,'This answer changed. Reopen the saved chat before reading it aloud.')
        ids={eid for claim in answer.get('claims',[]) for eid in claim.get('evidence_ids',[])}
        if ids and self.validator is not None:
            try:eligible=self.validator(ids,answer.get('_speech_legal_as_of'))
            except Exception:raise HTTPException(503,'The saved sources could not be rechecked. Retry or use the text with caution.') from None
            if not eligible:raise HTTPException(409,'Source review status changed. Ask the question again before reading this saved answer aloud.')
        segments=speech_segments(spoken_text(answer,claim_index))
        token=secrets.token_urlsafe(32);job_id=str(uuid4())
        with self.lock:
            self._expire()
            while len(self.jobs)>=self.max_jobs:self._remove(next(iter(self.jobs)))
            self.jobs[job_id]={'token_hash':hashlib.sha256(token.encode()).digest(),'segments':segments,
                'expires':self.clock()+self.ttl,'loading':set()}
        settings=self.service.settings
        return {'id':job_id,'token':token,'segments':segments,'expires_in':self.ttl,
            'voice_key':f'{settings.tts_model}:{settings.tts_voice}:speech_v1'}

    def _job(self,job_id,token):
        self._expire();job=self.jobs.get(str(job_id))
        if not job or not hmac.compare_digest(job['token_hash'],hashlib.sha256(token.encode()).digest()):
            raise HTTPException(404,'Speech session expired or unavailable. Start playback again.')
        return job

    def segment(self,job_id,token,index):
        key=(str(job_id),index)
        with self.lock:
            job=self._job(job_id,token)
            if index<0 or index>=len(job['segments']):raise HTTPException(404,'Speech segment not found.')
            if key in self.audio:
                self.audio.move_to_end(key);return self.audio[key]
            if index in job['loading']:raise HTTPException(409,'This speech segment is already being prepared.')
            job['loading'].add(index);text=job['segments'][index]
        try:
            from .media import media_slot
            with media_slot():result=self.service.speak(text)
            with self.lock:
                if self.jobs.get(str(job_id)) is not job or job['expires']<=self.clock():
                    raise HTTPException(404,'Speech session ended. Start playback again.')
                size=len(result['audio'])
                while self.audio and self.bytes+size>self.max_audio_bytes:
                    _,old=self.audio.popitem(last=False);self.bytes-=len(old['audio'])
                if size<=self.max_audio_bytes:
                    self.audio[key]=result;self.bytes+=size
            return result
        finally:
            with self.lock:job['loading'].discard(index)

    def cancel(self,job_id,token):
        with self.lock:
            self._job(job_id,token);self._remove(str(job_id))


class SpeechJobRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    turn_id:UUID
    answer_request_id:str | None=Field(default=None,max_length=80)
    claim_index:int | None=Field(default=None,ge=0,le=7)


def speech_job_router(settings,jobs):
    router=APIRouter(prefix='/api/media/speech-jobs')
    def enabled():
        if not settings.feature_tts or jobs is None:raise HTTPException(503,'English voice playback is temporarily disabled.')
    @router.post('')
    async def create(request:SpeechJobRequest,response:Response,user:AuthUser=Depends(require_user)):
        enabled();response.headers['Cache-Control']='private, no-store'
        return await run_in_threadpool(jobs.create,user.id,request.turn_id,request.answer_request_id,request.claim_index)
    @router.post('/{job_id}/{index}')
    async def segment(job_id:UUID,index:int,response:Response,x_speech_token:str=Header(default='',max_length=128)):
        enabled();response.headers['Cache-Control']='private, no-store'
        return await run_in_threadpool(jobs.segment,str(job_id),x_speech_token,index)
    @router.delete('/{job_id}',status_code=204)
    async def cancel(job_id:UUID,x_speech_token:str=Header(default='',max_length=128)):
        enabled();await run_in_threadpool(jobs.cancel,str(job_id),x_speech_token)
    return router
