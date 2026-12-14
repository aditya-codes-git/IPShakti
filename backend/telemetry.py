"""Request-scoped measurements. Never capture prompts, credentials or user IDs."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import wraps
import json
import hashlib
import math
import re
import logging
from time import perf_counter
from uuid import uuid4


@dataclass
class Trace:
    sink: object = field(default=None, repr=False)
    request_id: str = field(default_factory=lambda: str(uuid4()))
    stages: list = field(default_factory=list)
    providers: list = field(default_factory=list)
    attempts: list = field(default_factory=list)
    context: dict = field(default_factory=dict)

    def report(self):
        return {'request_id': self.request_id, 'stages': self.stages,
                'providers': self.providers, 'attempts': self.attempts, 'context': self.context}


current_trace: ContextVar[Trace | None] = ContextVar('ipshakti_trace', default=None)


@contextmanager
def trace_request(sink=None):
    trace = Trace(sink=sink)
    token = current_trace.set(trace)
    try:
        yield trace
    finally:
        current_trace.reset(token)


@contextmanager
def stage(name):
    from .progress import publish
    publish(name)
    trace = current_trace.get()
    started = perf_counter()
    outcome = 'ok'
    try:
        yield
    except Exception:
        outcome = 'error'
        raise
    finally:
        if trace is not None:
            trace.stages.append({'stage': name, 'ms': round((perf_counter()-started)*1000, 2), 'outcome': outcome})


def observed(name):
    def decorate(function):
        @wraps(function)
        def measured(*args, **kwargs):
            trace = current_trace.get()
            attempt = None
            if trace is not None and name == 'provider_request':
                owner = args[0]
                provider = owner.provider
                model = getattr(owner.settings, provider+'_model', None)
                # Hash the instruction template, never the user/evidence packet.
                system = args[1] if len(args) > 1 else kwargs.get('system', '')
                attempt = {'provider': provider, 'model': model,
                    'prompt_sha256': hashlib.sha256(system.encode()).hexdigest(),
                    'outcome': 'ok', 'http_status': None}
            with stage(name):
                try:
                    result = function(*args, **kwargs)
                    if trace is not None and name == 'answer_pipeline':
                        settings = args[0].settings
                        routing = result.routing
                        trace.context.update({'application_status': result.status,
                            'corpus_release': settings.corpus_release,
                            'embedding_model': settings.embedding_model,
                            'embedding_revision': settings.embedding_revision,
                            'retrieval_mode': result.retrieval.get('mode'),
                            'knowledge_scope':result.retrieval.get('knowledge_scope'),
                            'legal_as_of':result.retrieval.get('legal_as_of'),
                            'preferred_provider': routing.get('preferred_provider'),
                            'used_provider': routing.get('used_provider')})
                    return result
                except Exception as error:
                    if attempt is not None:
                        attempt.update(outcome='error', exception_type=type(error).__name__,
                            http_status=getattr(getattr(error, 'response', None), 'status_code', None))
                    raise
                finally:
                    if attempt is not None:
                        trace.attempts.append(attempt)
        return measured
    return decorate


def provider_usage(provider, operation, usage=None, *, status=200, characters=None):
    trace = current_trace.get()
    if trace is None:
        return
    usage = usage if isinstance(usage, dict) else {}
    def number(value):
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0 else None
    # Explicit allowlist: provider response bodies and arbitrary usage keys stay out.
    trace.providers.append({'provider': provider, 'operation': operation, 'http_status': status,
        'input_tokens': number(usage.get('prompt_tokens', usage.get('input_tokens'))),
        'output_tokens': number(usage.get('completion_tokens', usage.get('output_tokens'))),
        'characters': number(characters)})


def quota_details(response):
    """Keep only standardized dimensions and numeric counts. Never log free text."""
    if response.status_code not in (400,413,429):
        return {}
    try:
        error=response.json().get('error',{})
        message=error.get('message','')
        if not isinstance(message,str):
            return {}
    except (ValueError,AttributeError):
        return {}
    if response.status_code==400 and error.get('code')=='json_validate_failed':
        return {'failure':'schema'}
    match=re.search(r'\b([io]?tpm|tpd|rpm|rpd)\b',message,re.I)
    if not match:
        return {}
    data={'limit_kind':match[1].upper()}
    for key,value in re.findall(r'\b(limit|used|requested)\s*:?\s*(\d+(?:\.\d+)?)',message,re.I):
        if len(value)<16:
            data[key.lower()]=float(value)
    return data


def provider_response(provider, response, **metrics):
    """Record only documented numeric quota headers, never arbitrary headers."""
    trace = current_trace.get()
    if trace is None:
        return
    item = {'provider': provider, 'operation': 'response_headers', 'http_status': response.status_code}
    for name in ('x-ratelimit-limit-requests', 'x-ratelimit-limit-tokens',
                 'x-ratelimit-remaining-requests', 'x-ratelimit-remaining-tokens', 'retry-after'):
        value = response.headers.get(name, '')
        try:
            number = float(value)
            if math.isfinite(number) and number >= 0:
                item[name] = number
        except ValueError:
            pass
    item.update(quota_details(response))
    for key in ('model','phase','max_output','ms','prompt_tokens','completion_tokens','reasoning_tokens'):
        if key in metrics:
            item[key]=metrics[key]
    trace.providers.append(item)


def log_trace(trace, *, environment, operation, http_status, elapsed_ms):
    report = {
        **trace.report(), 'environment': environment, 'operation': operation,
        'http_status': http_status, 'elapsed_ms': round(elapsed_ms, 2)}
    logging.getLogger('uvicorn.error').info('request_metrics %s', json.dumps(report, separators=(',', ':')))
    if trace.sink is not None:
        try:
            trace.sink(report)
        except Exception:
            logging.getLogger('uvicorn.error').warning('operations_summary_update_failed')
