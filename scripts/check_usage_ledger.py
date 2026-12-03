import uuid
from backend.config import Settings
from backend.repository import Repository
from backend.usage import UsageBudget, UsageLimitError
s=Settings()
r=Repository(s)
scope='test-' + str(uuid.uuid4())
a=UsageBudget(pool=r.pool,scope=scope)
b=UsageBudget(pool=r.pool,scope=scope)
try:
    with a.answer(500,2,6000,6,wait=0):
        try:
            with b.answer(500,2,6000,6,wait=0):
                raise AssertionError('Second client admitted')
        except UsageLimitError:
            pass
        event=a.charge(300)
        a.record(event,{}, {'total_tokens':100}, {},200)
    with b.state() as state:
        assert state['active'] is None
        assert state['events'][0]['tokens']==100
    print('PASS cross-client exclusion and actual usage reconciliation')
finally:
    with r.pool.connection() as conn:
        conn.execute('delete from ipshakti.provider_usage where scope=%s',(scope,))
    r.close()
