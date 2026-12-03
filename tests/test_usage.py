import pytest

from backend.usage import UsageBudget, UsageLimitError


def test_shared_calls_expire_and_concurrent_calls_are_blocked():
    now = [0]
    budget = UsageBudget(clock=lambda: now[0])
    with budget.admit('', 10, 1, 1000):
        with pytest.raises(UsageLimitError):
            with budget.admit('', 10, 1, 1000):
                pass
    with pytest.raises(UsageLimitError):
        with budget.admit('', 10, 1, 1000):
            pass
    now[0] = 60
    with budget.admit('', 10, 1, 1000):
        pass


def test_output_reserved_and_actual_usage_reconciled():
    budget = UsageBudget()
    with budget.admit('', 500, 6, 1000) as entry:
        budget.record(entry, {'total_tokens': 900})
    with pytest.raises(UsageLimitError):
        with budget.admit('', 1, 6, 1000):
            pass


def test_provider_cooldown_blocks_even_with_budget_remaining():
    now = [0]
    budget = UsageBudget(clock=lambda: now[0])
    budget.cooldown()
    with pytest.raises(UsageLimitError):
        with budget.admit('', 1, 6, 6000):
            pass
    now[0] = 60
    with budget.admit('', 1, 6, 6000):
        pass
