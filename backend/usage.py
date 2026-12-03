"""Atomic answer reservations and provider accounting. No prompt storage."""
import hashlib
import json
import math
import re
import time
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from threading import RLock

class UsageLimitError(RuntimeError):
    pass

def duration(value, default=60):
    try:
        return max(0, float(value))
    except (TypeError, ValueError):
        parts = re.findall(r'(\d+(?:\.\d+)?)(ms|s|m|h)', str(value))
        return sum(float(n) * {'ms': .001, 's': 1, 'm': 60, 'h': 3600}[u] for n, u in parts) if parts else default

class UsageBudget:
    def __init__(self, pool=None, scope='test', clock=time.time):
        self.pool, self.scope, self.clock = pool, scope, clock
        self.lock = RLock()
        self.memory = {}
        self.current = ContextVar('groq_reservation', default=None)

    @contextmanager
    def state(self):
        if self.pool is None:
            with self.lock:
                yield self.memory
        else:
            error = None
            with self.pool.connection() as conn, conn.transaction():
                conn.execute('insert into ipshakti.provider_usage(scope) values (%s) on conflict do nothing', (self.scope,))
                state = conn.execute('select state from ipshakti.provider_usage where scope=%s for update', (self.scope,)).fetchone()['state']
                try:
                    yield state
                except BaseException as exc:
                    error = exc
                conn.execute('update ipshakti.provider_usage set state=%s::jsonb where scope=%s', (json.dumps(state), self.scope))
            if error is not None:
                raise error

    def estimate(self, payload):
        size = len(json.dumps(payload, ensure_ascii=False).encode('utf-8'))
        with self.state() as state:
            ratios = state.get('input_ratios', [])
            ratio = max([.27] + ratios[-30:])
        return math.ceil(size * ratio * 1.15) + 128

    @contextmanager
    def answer(self, tokens, calls, token_limit, call_limit, wait=20):
        deadline = time.monotonic() + wait
        while True:
            attempt = self._answer_once(tokens, calls, token_limit, call_limit, wait=0)
            try:
                attempt.__enter__()
                break
            except UsageLimitError as exc:
                if 'exceeds the configured' in str(exc) or time.monotonic() >= deadline:
                    raise
                time.sleep(min(.5, max(0, deadline - time.monotonic())))
        try:
            yield
        finally:
            attempt.__exit__(None, None, None)

    @contextmanager
    def _answer_once(self, tokens, calls, token_limit, call_limit, wait=0):
        owner = str(uuid.uuid4())
        deadline = time.monotonic() + wait
        while True:
            busy = False
            with self.state() as state:
                now = self.clock()
                state['events'] = [e for e in state.get('events', []) if now - e['at'] < 60]
                active = state.get('active')
                if active and active['expires'] <= now:
                    # Charge uncertain spend after a crashed worker for one full minute.
                    state['events'].append({'at': now, 'tokens': active['tokens'], 'calls': active['calls']})
                    state['active'] = active = None
                if active:
                    busy = True
                else:
                    if now < state.get('blocked_until', 0):
                        raise UsageLimitError(f"Provider cooldown. Retry in {math.ceil(state['blocked_until'] - now)} seconds.")
                    if tokens > token_limit:
                        raise UsageLimitError('This answer exceeds the configured token budget. Ask a narrower question.')
                    events = state['events']
                    if sum(e['tokens'] for e in events) + tokens > token_limit or sum(e['calls'] for e in events) + calls > call_limit:
                        seconds = math.ceil(min(e['at'] + 60 for e in events) - now) if events else 60
                        raise UsageLimitError(f'Shared minute budget is in use. Retry in {max(1, seconds)} seconds.')
                    for name, needed in [('tokens', tokens), ('requests', calls)]:
                        limit = state.get(name, {})
                        if now < limit.get('reset', 0) and limit.get('remaining', needed) < needed:
                            raise UsageLimitError(f"Provider {name} budget is low. Retry in {math.ceil(limit['reset'] - now)} seconds.")
                    state['active'] = {'owner': owner, 'expires': now + 120, 'tokens': tokens, 'calls': calls}
            if not busy:
                break
            if time.monotonic() >= deadline:
                raise UsageLimitError('Another answer is still being checked. Retry shortly.')
            time.sleep(.25)
        context = self.current.set(owner)
        try:
            yield
        finally:
            self.current.reset(context)
            with self.state() as state:
                if (state.get('active') or {}).get('owner') == owner:
                    state['active'] = None

    def charge(self, estimate):
        with self.state() as state:
            active = state.get('active')
            if not active or active['owner'] != self.current.get() or active['calls'] < 1:
                raise UsageLimitError('No answer budget is reserved for this API call.')
            if estimate > active['tokens']:
                raise UsageLimitError('Answer size exceeded its reservation. Ask a narrower question.')
            active['tokens'] -= estimate
            active['calls'] -= 1
            event = {'id': str(uuid.uuid4()), 'at': self.clock(), 'tokens': estimate, 'calls': 1}
            state['events'].append(event)
            return event['id']

    def record(self, event_id, payload, usage, headers, status):
        with self.state() as state:
            now = self.clock()
            actual = usage.get('total_tokens') if isinstance(usage, dict) else None
            for event in state.get('events', []):
                if event.get('id') == event_id and isinstance(actual, int) and actual >= 0:
                    delta = event['tokens'] - actual
                    event['tokens'] = actual
                    event['at'] = now
                    active = state.get('active')
                    if active and active['owner'] == self.current.get():
                        active['tokens'] += delta
            prompt = usage.get('prompt_tokens') if isinstance(usage, dict) else None
            if isinstance(prompt, int) and prompt > 0:
                ratios = state.setdefault('input_ratios', [])
                ratios.append(prompt / max(1, len(json.dumps(payload, ensure_ascii=False).encode('utf-8'))))
                state['input_ratios'] = ratios[-30:]
            for name in ('tokens', 'requests'):
                try:
                    state[name] = {'remaining': int(headers[f'x-ratelimit-remaining-{name}']), 'reset': now + duration(headers[f'x-ratelimit-reset-{name}'])}
                except (KeyError, ValueError, TypeError):
                    pass
            if status == 429:
                state['blocked_until'] = now + duration(headers.get('retry-after'))

def usage_scope(settings):
    return hashlib.sha256((settings.groq_api_key + ':' + settings.groq_model).encode()).hexdigest()
