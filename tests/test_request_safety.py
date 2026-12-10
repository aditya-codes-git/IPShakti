"""Direct ASGI tests: hostile input must stop before parsing or provider work."""
import pytest
from backend.request_safety import RequestSafetyMiddleware, JSON_LIMIT, LIMITS, valid_host


def finish(coroutine):
    """These fake ASGI endpoints do not suspend or need a socket-backed event loop."""
    try:
        coroutine.send(None)
    except StopIteration:
        return
    raise AssertionError('Unexpected suspension in fake ASGI endpoint')


def run_request(headers=(), body=b'', path='/api/chat', method='POST', chunks=None, maximum=8):
    output=[];seen=[]
    packets=list(chunks or [{'type':'http.request','body':body,'more_body':False}])
    async def receive():
        if packets:return packets.pop(0)
        return {'type':'http.disconnect'}
    async def send(message):output.append(message)
    async def app(scope,receive,send):
        seen.append((scope['path'],await receive()))
        await send({'type':'http.response.start','status':200,'headers':[]})
        await send({'type':'http.response.body','body':b'ok'})
    middleware=RequestSafetyMiddleware(app,max_active_bodies=maximum)
    scope={'type':'http','method':method,'path':path,'headers':[(b'host',b'ipshakti.onrender.com'),*headers]}
    finish(middleware(scope,receive,send))
    return next((item['status'] for item in output if item['type']=='http.response.start'),None),seen


@pytest.mark.parametrize('host',[b'ipshakti.onrender.com',b'localhost:8000',b'127.0.0.1',b'[::1]:8000'])
def test_real_hosts_and_loopback_work(host):
    assert valid_host(host)


@pytest.mark.parametrize('host',[b'example.com/healthz?',b'example.com#ignored',b'example.com\\healthz',b'user@example.com',b'[::1%evil/path]',b'example.com:999999'])
def test_url_boundary_and_authority_poisoning_hosts_are_rejected(host):
    assert not valid_host(host)


def test_duplicate_or_poisoned_host_never_reaches_application():
    status,seen=run_request(headers=[(b'host',b'example.com/healthz?')])
    assert status==400 and not seen


@pytest.mark.parametrize('path',['//server/share','/\\server/share','/assets/\x00name'])
def test_unc_and_control_paths_stop_before_windows_filesystem_lookup(path):
    status,seen=run_request(path=path)
    assert status==400 and not seen


@pytest.mark.parametrize('range_header',[b'bytes=0-1,0-1',b'bytes=0-10-20',b'bytes='+b'1'*5000+b'-'])
def test_expensive_range_forms_are_rejected_before_static_response(range_header):
    status,seen=run_request(headers=[(b'range',range_header)],method='GET')
    assert status==416 and not seen


@pytest.mark.parametrize('range_header',[b'bytes=0-100',b'bytes=0-',b'bytes=-100'])
def test_normal_single_file_ranges_remain_supported(range_header):
    assert run_request(headers=[(b'range',range_header)],method='GET')[0]==200


def test_declared_oversized_json_stops_before_body_receive_or_authentication():
    status,seen=run_request(headers=[(b'content-length',str(JSON_LIMIT+1).encode())])
    assert status==413 and not seen


def test_chunked_body_cannot_bypass_the_json_limit():
    packets=[{'type':'http.request','body':b'x'*JSON_LIMIT,'more_body':True},
             {'type':'http.request','body':b'x','more_body':False}]
    status,seen=run_request(chunks=packets)
    assert status==413 and not seen


def test_valid_json_is_replayed_exactly_once_without_losing_unicode():
    data='{"question":"दवा क्या है?"}'.encode()
    status,seen=run_request(headers=[(b'content-length',str(len(data)).encode())],body=data)
    assert status==200 and seen[0][1]['body']==data


def test_voice_and_image_limits_preserve_existing_upload_contracts():
    assert LIMITS['/api/media/transcribe']==5*1024*1024
    assert LIMITS['/api/media/extract-label']==6*1024*1024
    data=b'a'*(JSON_LIMIT+1)
    assert run_request(path='/api/media/transcribe',body=data)[0]==200
    assert run_request(path='/api/media/extract-label',body=data)[0]==200


@pytest.mark.parametrize('headers',[[(b'content-length',b'-1')],[(b'content-length',b'0'),(b'content-length',b'0')],
    [(b'content-length',b'1'),(b'transfer-encoding',b'chunked')]])
def test_ambiguous_framing_is_rejected(headers):
    status,seen=run_request(headers=headers)
    assert status==400 and not seen


def test_password_gate_keeps_its_small_limit():
    assert run_request(path='/staging/access',body=b'a'*2049)[0]==413


def test_admission_rejection_does_not_turn_into_a_rate_or_token_quota():
    class Pause:
        def __await__(self):
            yield 'held'
    statuses=[]; hold=True
    async def app(scope,receive,send):
        await receive()
        if hold:await Pause()
    middleware=RequestSafetyMiddleware(app,max_active_bodies=1)
    scope={'type':'http','method':'POST','path':'/api/chat','headers':[(b'host',b'localhost')]}
    async def receive():return {'type':'http.request','body':b'{}','more_body':False}
    async def send(message):
        if message['type']=='http.response.start':statuses.append(message['status'])
    first=middleware(scope,receive,send)
    assert first.send(None)=='held'
    finish(middleware(scope,receive,send))
    assert statuses==[503]
    finish(first)
    hold=False
    # Capacity is available immediately after completion, not after a time window.
    finish(middleware(scope,receive,send))


def test_request_guard_is_outermost_in_real_application():
    from unittest.mock import Mock
    from backend.main import create_app
    assert create_app(Mock()).user_middleware[0].cls is RequestSafetyMiddleware


def test_detached_answer_capacity_is_checked_after_ownership_before_generation(monkeypatch):
    from unittest.mock import Mock
    from uuid import uuid4
    from fastapi import HTTPException
    from backend import conversations
    from backend.auth import AuthUser
    from backend.config import Settings
    store=Mock(spec=conversations.ChatStore);service=Mock();owner=AuthUser(id=uuid4());conversation_id=uuid4()
    router=conversations.conversation_router(store,service,Settings(_env_file=None))
    endpoint=next(route.endpoint for route in router.routes if route.path.endswith('/turns'))
    async def immediate(function,*args):return function(*args)
    monkeypatch.setattr(conversations,'run_in_threadpool',immediate)
    monkeypatch.setattr(conversations,'_answer_tasks',set(range(8)))
    request=conversations.SavedTurnRequest(id=uuid4(),question='What does Section 3(p) mean?')
    with pytest.raises(HTTPException) as failure:
        finish(endpoint(conversation_id,request,Mock(),stream=True,user=owner))
    assert failure.value.status_code==503
    assert failure.value.headers['Retry-After']=='2'
    store.assert_owned.assert_called_once_with(owner.id,conversation_id)
    service.respond.assert_not_called()
