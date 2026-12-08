"""One opt-in real-provider follow-up through the saved-chat route; all test writes roll back."""
import json
from pathlib import Path
import sys
from uuid import uuid4
from contextlib import contextmanager
from types import SimpleNamespace
from datetime import datetime, timezone
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import psycopg
from psycopg.rows import dict_row
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.config import Settings
from backend.auth import AuthUser, require_user
from backend.conversations import ChatStore, CreateConversation, SavedTurnRequest, conversation_router
from backend.embeddings import create_embedder
from backend.generation import Generator
from backend.repository import Repository
from backend.service import ChatService
from backend.telemetry import trace_request


def main():
    settings = Settings(_env_file=ROOT / '.env.staging')
    if settings.app_env != 'staging':
        raise SystemExit('Isolated staging is required.')
    repository = Repository(settings)
    service = ChatService(settings, repository, create_embedder(settings), Generator(settings,'groq'), Generator(settings,'nvidia'), fallback_only_capacity=True)
    conn = psycopg.connect(settings.database_url,sslmode='require',connect_timeout=12,row_factory=dict_row)
    try:
        owner = uuid4()
        conn.execute("insert into auth.users(id,aud,role) values (%s,'authenticated','authenticated')", (owner,))
        @contextmanager
        def connection():
            with conn.transaction():
                yield conn
        store = ChatStore(SimpleNamespace(pool=SimpleNamespace(connection=connection),settings=settings))
        root = CreateConversation(conversation_id=uuid4(),id=uuid4(),question='I make herbal tea using tulsi and ashwagandha grown by local farmers. Can I sell it as Ayurveda Aahara and write “helps manage diabetes” on the packet? What should I check before printing the labels?')
        store.create(owner,root)
        # Root is conversational user input only. No synthetic legal answer is provided.
        app = FastAPI(); app.include_router(conversation_router(store,service,settings))
        app.dependency_overrides[require_user] = lambda:AuthUser(id=owner)
        with TestClient(app) as client, trace_request() as trace:
            result=client.post(f'/api/conversations/{root.conversation_id}/turns',json=SavedTurnRequest(id=uuid4(),question='so now').model_dump(mode='json'))
            result.raise_for_status(); answer=result.json()
        checks={'context_resolved':answer['context']['resolution']=='resolved',
            'correct_root':answer['context']['root_turn_id']==str(root.id),
            'fresh_hybrid_retrieval':answer['retrieval'].get('mode')=='cloudflare_hybrid',
            'not_scope_refusal':'outside the checked' not in answer['message'],
            'checked_claims_shown':answer['status']=='answered' and bool(answer['claims']),
            'original_message_retained':store.get(owner,root.conversation_id)['turns'][-1]['question']=='so now'}
        report={'checked_at':datetime.now(timezone.utc).isoformat(),'scope':'Local saved-chat HTTP route with test auth override, real staging retrieval and real answer providers. Not deployed authenticated HTTP inference; not independent legal review.',
            'checks':checks,'passed':all(checks.values()),'answer':answer,'provider_usage':trace.providers}
        (ROOT/'planning/stage4/live-context-answer.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({'checks':checks,'passed':report['passed'],'routing':answer['routing']}),flush=True)
        if not report['passed']:raise SystemExit(1)
    finally:
        conn.rollback();conn.close();repository.close()


if __name__=='__main__':main()
