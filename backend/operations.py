"""Bounded, process-local operational summaries; never store user text or account IDs."""
from collections import Counter, deque
from math import ceil
from threading import RLock
from time import monotonic

from fastapi import APIRouter, Depends, HTTPException, Response
from .auth import require_user
from .knowledge import role_ids


class Operations:
    def __init__(self, repository, clock=monotonic):
        self.repository = repository
        self.clock = clock
        self.started = clock()
        self.lock = RLock()
        self.inventory_lock = RLock()
        self.samples = deque(maxlen=300)
        self.cached = None
        self.cached_at = float('-inf')

    def record(self, report):
        # Strict allowlist: a future trace field cannot accidentally capture text.
        context = report.get('context', {})
        sample = {'http_status':report['http_status'],'elapsed_ms':report['elapsed_ms'],
            'operation':report['operation'],'status':context.get('application_status'),
            'retrieval_mode':context.get('retrieval_mode'),
            'language_status':context.get('language_status'),
            'input_tokens':sum(p.get('input_tokens') or 0 for p in report.get('providers',[])),
            'output_tokens':sum(p.get('output_tokens') or 0 for p in report.get('providers',[])),
            'provider_errors':sum(a.get('outcome')=='error' for a in report.get('attempts',[]))}
        if sample['operation'] in ('/api/chat','/api/conversations/{conversation_id}/turns'):
            with self.lock:
                self.samples.append(sample)

    def inventory(self):
        # One in-flight inventory query per process; retries are bounded by DB timeout.
        with self.inventory_lock:
            if self.clock()-self.cached_at < 30:
                return self.cached
            try:
                rows = self.repository.source_inventory()
                snapshot = {'available':True,'eligible_passages':sum(r['eligible_passages'] for r in rows),
                    'sources':rows,'error':None}
            except Exception:
                snapshot = {'available':False,'eligible_passages':None,'sources':[],
                    'error':'Source inventory unavailable; check database connectivity and migrations.'}
            self.cached = snapshot
            self.cached_at = self.clock()
            return snapshot

    def summary(self):
        with self.lock:
            samples = list(self.samples)
        times = sorted(s['elapsed_ms'] for s in samples if s['status'])
        def percentile(p):
            return times[min(len(times)-1, max(0, ceil(len(times)*p)-1))] if times else None
        return {'scope':'Current process, last 300 chat HTTP completions; resets on restart. Not a billing ledger.',
            'uptime_seconds':round(self.clock()-self.started),'chat_requests':len(samples),
            'application_statuses':dict(Counter(s['status'] for s in samples if s['status'])),
            'http_statuses':dict(Counter(str(s['http_status']) for s in samples)),
            'retrieval_modes':dict(Counter(s['retrieval_mode'] for s in samples if s['retrieval_mode'])),
            'language_statuses':dict(Counter(s['language_status'] for s in samples if s['language_status'])),
            'answer_latency_ms':{'p50':percentile(.5),'p95':percentile(.95),'samples':len(times)},
            'reported_tokens':{'input':sum(s['input_tokens'] for s in samples),'output':sum(s['output_tokens'] for s in samples)},
            'provider_errors':sum(s['provider_errors'] for s in samples)}


def operations_router(settings, operations):
    router = APIRouter(prefix='/api/operations')
    admins = role_ids(settings.knowledge_admin_user_ids)

    @router.get('/status')
    def status(response:Response,user=Depends(require_user)):
        if user.id not in admins:
            raise HTTPException(403,'Operations access is restricted to authorized administrators.')
        response.headers['Cache-Control']='private, no-store'
        return {'metrics':operations.summary(),'inventory':operations.inventory()}

    return router
