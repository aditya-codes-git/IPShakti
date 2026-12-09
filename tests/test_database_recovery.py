from unittest.mock import Mock
from fastapi.testclient import TestClient
from psycopg_pool import PoolTimeout
from backend.config import Settings


def test_database_timeout_returns_safe_retryable_json(monkeypatch):
    from backend.main import create_app
    from backend.auth import require_user,AuthUser
    from uuid import uuid4
    monkeypatch.setattr('backend.main.get_settings',lambda:Settings(_env_file=None))
    pipeline=Mock();app=create_app(pipeline)
    app.dependency_overrides[require_user]=lambda:AuthUser(id=uuid4())
    pipeline.chat.side_effect=PoolTimeout('private database address')
    with TestClient(app) as client:r=client.post('/api/chat',json={'question':'Explain Section 3(p)'})
    assert r.status_code==503 and r.headers['retry-after']=='5'
    assert 'private database' not in r.text and 'no-store' in r.headers['cache-control']


def test_pool_checks_connections_and_allows_connect_timeout_headroom(monkeypatch):
    import backend.repository as module
    constructor=Mock();constructor.check_connection=module.ConnectionPool.check_connection
    monkeypatch.setattr(module,'ConnectionPool',constructor)
    repo=module.Repository(Settings(_env_file=None,database_url='synthetic'))
    repo.pool
    options=constructor.call_args.kwargs
    assert options['check'] is constructor.check_connection
    assert options['timeout']>options['kwargs']['connect_timeout']
    assert options['min_size']==1 and options['max_size']==3 and options['max_waiting']==8
