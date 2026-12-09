"""Phase 5 real-provider conversation with stage-only streaming; isolated test data rolls back."""
import json
from pathlib import Path
import sys
from uuid import uuid4
from contextlib import contextmanager
from types import SimpleNamespace
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import psycopg
from psycopg.rows import dict_row
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.config import Settings
from backend.auth import AuthUser,require_user
from backend.conversations import ChatStore,CreateConversation,SavedTurnRequest,conversation_router
from backend.embeddings import create_embedder
from backend.generation import Generator
from backend.repository import Repository
from backend.service import ChatService


def main():
    settings=Settings(_env_file=ROOT/'.env.staging')
    if settings.app_env!='staging':raise SystemExit('Isolated staging required')
    repo=Repository(settings)
    service=ChatService(settings,repo,create_embedder(settings),Generator(settings,'groq'),Generator(settings,'nvidia'),fallback_only_capacity=True)
    conn=psycopg.connect(settings.database_url,sslmode='require',connect_timeout=12,row_factory=dict_row)
    questions=['An Ayurvedic manufacturer calls its medicine “patent or proprietary”. Does that mean it owns a patent?',
        'Then what does that term mean?', 'How can I verify your explanation?']
    results=[];stage_checks=[]
    try:
        owner=uuid4();conn.execute("insert into auth.users(id,aud,role) values (%s,'authenticated','authenticated')",(owner,))
        @contextmanager
        def connection():
            with conn.transaction():yield conn
        store=ChatStore(SimpleNamespace(pool=SimpleNamespace(connection=connection),settings=settings))
        root=CreateConversation(conversation_id=uuid4(),id=uuid4(),question=questions[0]);store.create(owner,root)
        app=FastAPI();app.include_router(conversation_router(store,service,settings))
        app.dependency_overrides[require_user]=lambda:AuthUser(id=owner)
        with TestClient(app) as client:
            for index,question in enumerate(questions):
                request=SavedTurnRequest(id=root.id if index==0 else uuid4(),question=question)
                response=client.post(f'/api/conversations/{root.conversation_id}/turns?stream=true',json=request.model_dump(mode='json'))
                response.raise_for_status();events=[json.loads(line) for line in response.text.splitlines()];assert events[-1]['type']=='answer';answer=events[-1]['answer'];stages=[event['stage'] for event in events if event['type']=='progress'];stage_checks.append({'stages':stages,'only_stage_metadata':all(set(event)=={'type','stage'} for event in events if event['type']=='progress')});results.append({'question':question,'answer':answer})
                print(json.dumps({'turn':index+1,'status':answer['status'],'kind':answer['routing'].get('dialogue',{}).get('kind'),
                    'claims':len(answer['claims']),'retrieval':answer['retrieval'].get('mode'),'message':answer['message'][:170]}),flush=True)
        checks={'streamed_actual_legal_stages':all({'retrieving','verifying','saving'}<=set(item['stages']) for item in stage_checks[:2]),'no_unverified_text_events':all(item['only_stage_metadata'] for item in stage_checks), 'all_answered':all(item['answer']['status']=='answered' for item in results),
            'meaning_has_checked_claims':bool(results[1]['answer']['claims']),
            'meaning_retrieves_fresh_sources':results[1]['answer']['retrieval'].get('mode')=='cloudflare_hybrid',
            'meaning_uses_context':results[1]['answer']['context']['intent']=='followup',
            'verification_is_conversational':results[2]['answer']['routing'].get('dialogue',{}).get('kind')=='verification',
            'verification_links_sources':bool(results[2]['answer']['evidence']),
            'no_poc_scope_refusal':all('checked POC coverage' not in item['answer']['message'] for item in results)}
        report={'checked_at':datetime.now(timezone.utc).isoformat(),'checks':checks,'passed':all(checks.values()),'stage_observations':stage_checks,'results':results,
            'scope':'Local saved-chat HTTP with test auth override, real staging database, semantic planner, Cloudflare and answer providers. All synthetic data rolled back. Not signed-in deployed HTTP inference, network-flush timing, physical device acceptance or independent legal review.'}
        (ROOT/'planning/stage5/live-conversation-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(checks),flush=True)
        if not report['passed']:raise SystemExit(1)
    finally:conn.rollback();conn.close();repo.close()


if __name__=='__main__':main()
