import pytest
from backend.usage import UsageBudget, UsageLimitError, duration

def test_answer_reserves_both_calls_and_releases_unused_budget():
    budget = UsageBudget()
    with budget.answer(900, 2, 1000, 6, wait=0):
        event = budget.charge(500)
        budget.record(event, {}, {'total_tokens': 100}, {}, 200)
        event = budget.charge(400)
        budget.record(event, {}, {'total_tokens': 100}, {}, 200)
    assert sum(e['tokens'] for e in budget.memory['events']) == 200
    with budget.answer(700, 2, 1000, 6, wait=0):
        pass

def test_busy_is_distinct_from_token_exhaustion():
    budget = UsageBudget()
    with budget.answer(100, 2, 1000, 6, wait=0):
        with pytest.raises(UsageLimitError, match='Another answer'):
            with budget.answer(100, 2, 1000, 6, wait=0):
                pass
    with pytest.raises(UsageLimitError, match='exceeds'):
        with budget.answer(1001, 2, 1000, 6, wait=0):
            pass

def test_headers_and_actual_usage_update_limits_and_estimator():
    now = [0]
    budget = UsageBudget(clock=lambda: now[0])
    before = budget.estimate({'text': 'hello'})
    with budget.answer(1000, 2, 6000, 6, wait=0):
        event = budget.charge(500)
        budget.record(event, {'text': 'hello'}, {'total_tokens': 300, 'prompt_tokens': 200}, {
            'x-ratelimit-remaining-tokens': '100', 'x-ratelimit-reset-tokens': '1m2.5s',
            'x-ratelimit-remaining-requests': '999', 'x-ratelimit-reset-requests': '2h'}, 200)
    assert budget.estimate({'text': 'hello'}) > before
    with pytest.raises(UsageLimitError, match='Provider tokens'):
        with budget.answer(200, 2, 6000, 6, wait=0):
            pass
    now[0] = 63
    with budget.answer(200, 2, 6000, 6, wait=0):
        pass

def test_429_honors_retry_after_and_missing_usage_keeps_reservation():
    now = [0]
    budget = UsageBudget(clock=lambda: now[0])
    with budget.answer(1000, 2, 6000, 6, wait=0):
        event = budget.charge(500)
        budget.record(event, {}, None, {'retry-after': '7'}, 429)
    assert budget.memory['events'][0]['tokens'] == 500
    with pytest.raises(UsageLimitError, match='cooldown'):
        with budget.answer(200, 2, 6000, 6, wait=0):
            pass
    now[0] = 8
    with budget.answer(200, 2, 6000, 6, wait=0):
        pass

def test_call_count_and_crashed_reservation_expiry():
    now = [0]
    budget = UsageBudget(clock=lambda: now[0])
    with budget.answer(1000, 2, 6000, 2, wait=0):
        budget.charge(100)
        budget.charge(100)
    with pytest.raises(UsageLimitError, match='minute budget'):
        with budget.answer(100, 2, 6000, 2, wait=0):
            pass
    now[0] = 61
    with budget.answer(100, 2, 6000, 2, wait=0):
        pass
    budget.memory['active'] = {'owner': 'dead', 'expires': 60, 'tokens': 6000, 'calls': 2}
    with pytest.raises(UsageLimitError, match='minute budget'):
        with budget.answer(100, 2, 6000, 2, wait=0):
            pass

def test_durations():
    assert duration('1h2m3.5s') == 3723.5
    assert duration('500ms') == .5
    assert duration('invalid') == 60


def test_queue_waits_for_budget_reset_without_changing_minute_window(monkeypatch):
    now = [0.0]
    monkeypatch.setattr('backend.usage.time.monotonic', lambda: now[0])
    monkeypatch.setattr('backend.usage.time.sleep', lambda seconds: now.__setitem__(0, now[0] + seconds))
    budget = UsageBudget(clock=lambda: now[0])
    with budget.answer(100, 1, 6000, 1, wait=0):
        budget.charge(100)
    now[0] = 45
    with budget.answer(100, 1, 6000, 1):
        assert now[0] == 60


def test_queue_stops_after_twenty_seconds(monkeypatch):
    now = [0.0]
    monkeypatch.setattr('backend.usage.time.monotonic', lambda: now[0])
    monkeypatch.setattr('backend.usage.time.sleep', lambda seconds: now.__setitem__(0, now[0] + seconds))
    budget = UsageBudget(clock=lambda: now[0])
    with budget.answer(100, 1, 6000, 1, wait=0):
        budget.charge(100)
    with pytest.raises(UsageLimitError, match='40 seconds'):
        with budget.answer(100, 1, 6000, 1):
            pass
    assert now[0] == 20
