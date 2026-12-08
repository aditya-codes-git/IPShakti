"""Request-local inference bounds; never a shared user/key rate limiter."""
from contextvars import ContextVar
from dataclasses import dataclass
from functools import wraps
import time


class GenerationBudgetExceeded(TimeoutError):
    pass


class ProviderRefusal(ValueError):
    """Explicit provider safety refusal: do not route around it."""


@dataclass
class Budget:
    deadline: float
    calls: int = 0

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


def request_timeout():
    budget = current_budget.get()
    return budget.reserve() if budget else 25
