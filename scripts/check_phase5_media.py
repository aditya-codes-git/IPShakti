"""Opt-in real media checks; synthetic fixtures and rollback-only staging storage."""
import base64
from contextlib import contextmanager
from datetime import datetime,timezone
from io import BytesIO
import json
from pathlib import Path
import sys
from time import perf_counter
from types import SimpleNamespace
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import psycopg
from psycopg.rows import dict_row
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image,ImageDraw,ImageFont
from backend.auth import AuthUser,require_user
from backend.config import Settings
from backend.conversations import ChatStore,CreateConversation
from backend.media import MediaService,media_router
from backend.models import ChatResponse,Classification
from backend.speech_jobs import SpeechJobs,speech_job_router


def main():
    settings=Settings(_env_file=ROOT/'.env.staging')
    if settings.app_env!='staging':raise SystemExit('Isolated staging required.')
    settings=settings.model_copy(update={'feature_tts':True,'feature_label_review':True,'feature_fact_suggestions':True,'feature_voice_input':True})
    conn=psycopg.connect(settings.database_url,sslmode='require',connect_timeout=12,row_factory=dict_row)
    measurements={};checks={}
    try:
        owner=uuid4();conn.execute("insert into auth.users(id,aud,role) values (%s,'authenticated','authenticated')",(owner,))
        @contextmanager
        def connection():
            with conn.transaction():yield conn
        store=ChatStore(SimpleNamespace(pool=SimpleNamespace(connection=connection)))
        root=CreateConversation(id=uuid4(),conversation_id=uuid4(),question='Voice playback fixture')
        store.create(owner,root);attempt,_=store.start(owner,root.conversation_id,root)
        answer=ChatResponse(status='answered',message='What does traditional knowledge mean?',jurisdiction='India',
            classification=Classification(category='Not yet classified',rationale='Synthetic speech fixture'),
            corpus_release='media-fixture',request_id='phase5-media-fixture',routing={'dialogue':{'kind':'general'}})
        store.finish(owner,root.conversation_id,root.id,attempt,answer.model_dump(mode='json'),0)
        app=FastAPI();app.include_router(media_router(settings));app.include_router(speech_job_router(settings,SpeechJobs(store,MediaService(settings))))
        app.dependency_overrides[require_user]=lambda:AuthUser(id=owner)
        with TestClient(app) as client:
            started=perf_counter();response=client.post('/api/media/speech-jobs',json={'turn_id':str(root.id),'answer_request_id':answer.request_id})
            response.raise_for_status();job=response.json()
            audio_response=client.post(f"/api/media/speech-jobs/{job['id']}/0",headers={'X-Speech-Token':job['token']})
            audio_response.raise_for_status();audio=base64.b64decode(audio_response.json()['audio'])
            measurements['first_segment_roundtrip_ms']=round((perf_counter()-started)*1000)
            measurements['audio_bytes']=len(audio)
            checks['orpheus_wav']=audio.startswith(b'RIFF') and audio[8:12]==b'WAVE'
            response=client.post('/api/media/transcribe?language=en',content=audio,headers={'Content-Type':'audio/wav'})
            response.raise_for_status();transcript=response.json()
            checks['whisper_question']='traditional knowledge' in transcript['text'].lower() and transcript['review_required'] is True
            measurements['transcript']=transcript['text']
            client.delete(f"/api/media/speech-jobs/{job['id']}",headers={'X-Speech-Token':job['token']}).raise_for_status()
            image=Image.new('RGB',(1000,500),'white');draw=ImageDraw.Draw(image)
            font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',32)
            for index,line in enumerate(['AYURVEDA AAHARA','HERBAL TEA','Ingredients: Tulsi','ONLY FOR DIETARY USE','Licence No: 12345678901234']):draw.text((35,35+index*78),line,font=font,fill='black')
            output=BytesIO();image.save(output,format='PNG');image.close()
            image_data='data:image/png;base64,'+base64.b64encode(output.getvalue()).decode()
            response=client.post('/api/media/extract-label',json={'images':[image_data]});response.raise_for_status();extraction=response.json()
            checks['vision_observes_warning']='ONLY FOR DIETARY USE' in extraction['details']['label_text']
            checks['vision_regions_available']=bool(extraction['details'].get('regions'))
            measurements['region_count']=len(extraction['details'].get('regions',[]))
            measurements['extraction_uncertainties']=extraction['details']['uncertain_fields']
            response=client.post('/api/media/suggest-facts',json={'text':'We intend to sell this as food. We will not make disease-treatment claims.'})
            response.raise_for_status();suggestions=response.json()
            checks['suggestions_supported']=suggestions['facts']['intended_use']=='food' and bool(suggestions['supporting_text'])
            checks['no_invented_formulation']=suggestions['facts']['formulation_basis']=='unknown'
            measurements['suggested_facts']=suggestions['facts']
        report={'checked_at':datetime.now(timezone.utc).isoformat(),'checks':checks,'passed':all(checks.values()),'measurements':measurements,
            'scope':'Local authenticated media HTTP routes with test auth override, real Groq Orpheus/Whisper/vision/fact models, synthetic image and speech. Storage in isolated staging rolled back. No actual microphone, acoustic continuity, physical device or independently reviewed rule-pack validation.'}
        directory=ROOT/'planning/stage5';directory.mkdir(exist_ok=True)
        (directory/'live-media-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({'checks':checks,'measurements':measurements}),flush=True)
        if not report['passed']:raise SystemExit(1)
    finally:conn.rollback();conn.close()


if __name__=='__main__':main()
