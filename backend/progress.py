"""Request-local stage notifications. No prompts, claims or provider payloads are streamed."""
from contextvars import ContextVar
from contextlib import contextmanager

publisher=ContextVar('ipshakti_progress',default=None)
STAGES={
    'dialogue_interpretation':'understanding','normalization':'understanding',
    'embedding':'retrieving','retrieval':'retrieving','lexical_retrieval':'retrieving','generation':'drafting',
    'support_verification':'verifying','citation_verification':'verifying','translation':'translating',
    'turn_save':'saving','complex_research':'complex',
}


def publish(name):
    callback=publisher.get()
    if callback and name in STAGES:
        callback(STAGES[name])


@contextmanager
def progress_updates(callback):
    token=publisher.set(callback)
    try:yield
    finally:publisher.reset(token)
