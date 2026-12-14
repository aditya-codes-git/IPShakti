"""Request-local inference bounds; never a shared user/key rate limiter."""
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from functools import wraps
import time
import math
import httpx


class GenerationBudgetExceeded(TimeoutError):
    pass


class ProviderRefusal(ValueError):
    """Explicit provider safety refusal: do not route around it."""


class PresentationError(ValueError):
    """Draft failed the requested reading style, not a source-coverage finding."""
    def __init__(self, feedback):
        super().__init__('The draft did not meet the requested plain-language format.')
        self.feedback=feedback


class AuditUnavailable(Exception):
    """All available verifiers failed; redrafting cannot repair their outage."""
    def __init__(self, error):
        super().__init__('Answer verification could not complete.')
        self.error = error


@dataclass
class Budget:
    deadline: float
    calls: int = 0
    waited: float = 0
    cooldowns: dict = field(default_factory=dict)
    draft_capacity: dict = field(default_factory=dict)

    def fits_repeat(self,provider):
        info=self.draft_capacity.get(provider)
        if not info:
            return True
        prompt,remaining,limit,received=info
        return prompt <= remaining + max(0,time.monotonic()-received)*limit/60

    def reserve(self):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0 or self.calls >= 12:
            raise GenerationBudgetExceeded('Request inference budget exhausted.')
        self.calls += 1
        return min(25, remaining)


current_budget = ContextVar('generation_budget', default=None)


def bounded_answer(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        if current_budget.get() is not None:
            return function(*args, **kwargs)
        token = current_budget.set(Budget(time.monotonic() + 90))
        try:
            return function(*args, **kwargs)
        finally:
            current_budget.reset(token)
    return wrapped


def retry_delay(error):
    """Honor Retry-After; never retry a 429 immediately without guidance."""
    if isinstance(error, httpx.HTTPStatusError):
        value = error.response.headers.get('retry-after')
        if value:
            try:
                delay = float(value)
            except ValueError:
                try:
                    delay = (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds()
                except (ValueError, TypeError, OverflowError):
                    return None
            return max(0, delay) if math.isfinite(delay) else None
        return .5 if error.response.status_code in (500, 502, 503, 504, 529) else None
    return .5 if isinstance(error, httpx.TransportError) else None


def pause_for_retry(error):
    budget = current_budget.get()
    delay = retry_delay(error)
    if budget is None or delay is None or budget.waited + delay > 8 or budget.calls >= 12:
        return False
    if budget.deadline - time.monotonic() < delay + 5:
        return False
    time.sleep(delay)
    budget.waited += delay
    return True


def remember_provider_failure(provider, error):
    budget = current_budget.get()
    delay = retry_delay(error)
    if budget is not None and isinstance(error, httpx.HTTPStatusError):
        if error.response.status_code == 429 and delay is None:
            budget.cooldowns[provider] = (budget.deadline, error)
        elif delay is not None and error.response.status_code in (429, 503, 529):
            budget.cooldowns[provider] = (time.monotonic() + delay, error)


def request_timeout(provider=None):
    budget = current_budget.get()
    if budget and provider in budget.cooldowns:
        until, error = budget.cooldowns[provider]
        if until > time.monotonic():
            # Switch providers instead of sending a request before Retry-After.
            raise error
        budget.cooldowns.pop(provider, None)
    return budget.reserve() if budget else 25


def failure_kind(error):
    if isinstance(error,PresentationError):
        return 'presentation_unavailable'
    if isinstance(error, AuditUnavailable):
        return failure_kind(error.error)
    if isinstance(error, GenerationBudgetExceeded):
        return 'request_deadline'
    if isinstance(error, httpx.HTTPStatusError):
        code = error.response.status_code
        return 'rate_limited' if code == 429 else 'provider_unavailable' if code >= 500 else 'provider_configuration'
    if isinstance(error, httpx.TimeoutException):
        return 'provider_timeout'
    if isinstance(error, httpx.TransportError):
        return 'provider_unavailable'
    return 'invalid_output' if isinstance(error, ValueError) else 'pipeline_error'
