from unittest.mock import Mock, MagicMock
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.auth import AuthUser, require_user
from backend.config import Settings
from backend.operations import Operations, operations_router
from backend.telemetry import log_trace, trace_request


def test_metrics_are_bounded_allowlisted_and_chat_only():
    operations=Operations(Mock())
    report={'http_status':200,'elapsed_ms':30,'operation':'/api/chat','user_id':'private',
        'context':{'application_status':'answered','language_status':'translated_checked','retrieval_mode':'cloudflare_hybrid','question':'private'},
        'providers':[{'input_tokens':10,'output_tokens':2}],'attempts':[{'outcome':'error'}]}
    for _ in range(305):operations.record(report)
    operations.record({**report,'operation':'/api/health'})
    summary=operations.summary()
    assert summary['chat_requests']==300 and summary['reported_tokens']=={'input':3000,'output':600}
    assert summary['answer_latency_ms']=={'p50':30,'p95':30,'samples':300}
    assert summary['provider_errors']==300
    assert 'private' not in str(operations.samples) and 'private' not in str(summary)


def test_inventory_cache_returns_failure_instead_of_stale_healthy_state():
    repo=Mock();repo.source_inventory.return_value=[{'eligible_passages':2}]
    now=[0];operations=Operations(repo,clock=lambda:now[0])
    assert operations.inventory()['eligible_passages']==2
    operations.inventory();repo.source_inventory.assert_called_once()
    now[0]=31;repo.source_inventory.side_effect=RuntimeError('private connection string')
    assert operations.inventory()=={'available':False,'eligible_passages':None,'sources':[],
        'error':'Source inventory unavailable; check database connectivity and migrations.'}


def test_operations_status_requires_server_assigned_admin_and_never_calls_db_for_stranger():
    admin=uuid4();operations=Operations(Mock())
    settings=Settings(_env_file=None,knowledge_admin_user_ids=str(admin))
    app=FastAPI();app.include_router(operations_router(settings,operations))
    with TestClient(app) as client:
        assert client.get('/api/operations/status').status_code==401
        app.dependency_overrides[require_user]=lambda:AuthUser(id=uuid4())
        assert client.get('/api/operations/status').status_code==403
        operations.repository.source_inventory.assert_not_called()
        operations.repository.source_inventory.return_value=[]
        app.dependency_overrides[require_user]=lambda:AuthUser(id=admin)
        result=client.get('/api/operations/status')
        assert result.status_code==200 and result.headers['cache-control']=='private, no-store'


def test_completed_stream_metrics_can_be_recorded_after_request_context_exits():
    operations=Operations(Mock())
    with trace_request(sink=operations.record) as trace:
        trace.context.update(application_status='answered',language_status='original')
    log_trace(trace,environment='staging',operation='/api/conversations/{conversation_id}/turns',http_status=200,elapsed_ms=10)
    assert operations.summary()['application_statuses']=={'answered':1}


def test_monitor_failure_never_turns_an_answer_into_an_error():
    with trace_request(sink=Mock(side_effect=RuntimeError('monitor failed'))) as trace:
        log_trace(trace,environment='staging',operation='/api/chat',http_status=200,elapsed_ms=1)


def test_repository_readiness_uses_retrieval_eligibility():
    from backend.repository import Repository
    repo=Repository(Settings(_env_file=None,knowledge_enabled=True))
    conn=Mock();conn.execute.return_value.fetchone.return_value={'n':0}
    repo._pool=MagicMock();repo._pool.connection.return_value.__enter__.return_value=conn
    assert repo.count()==0
    sql=conn.execute.call_args.args[0]
    assert 's.active' in sql and 'knowledge_versions' in sql and 'technical_checked' in sql


def test_api_security_headers_on_failed_auth(monkeypatch):
    from backend.main import create_app
    monkeypatch.setattr('backend.main.get_settings',lambda:Settings(_env_file=None))
    with TestClient(create_app(Mock())) as client:
        result=client.get('/api/auth/me')
    assert result.status_code==401
    assert result.headers['cache-control']=='private, no-store'
    assert result.headers['x-content-type-options']=='nosniff'
    assert result.headers['x-frame-options']=='DENY'
