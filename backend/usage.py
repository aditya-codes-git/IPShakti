"""Process-wide provider admission control for the single-worker POC."""
import math
import time
from contextlib import contextmanager
from threading import Lock


class UsageLimitError(RuntimeError):
    pass


class UsageBudget:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = Lock()
        self.entries = []
        self.active = False
        self.blocked_until = 0

    @contextmanager
    def admit(self, payload: str, output_tokens: int, calls: int, tokens: int):
        # Input is an estimate; reserve maximum output before spending anything.
        reserve = math.ceil(len(payload.encode('utf-8')) / 3) + output_tokens + 256
        with self.lock:
            now = self.clock()
            self.entries = [entry for entry in self.entries if now - entry[0] < 60]
            if (self.active or now < self.blocked_until or len(self.entries) >= calls
                    or sum(entry[1] for entry in self.entries) + reserve > tokens):
                raise UsageLimitError('Shared API usage budget reached. Wait 60 seconds before retrying.')
            entry = [now, reserve]
            self.entries.append(entry)
            self.active = True
        try:
            yield entry
        finally:
            with self.lock:
                self.active = False

    def record(self, entry, usage):
        actual = usage.get('total_tokens') if isinstance(usage, dict) else None
        if isinstance(actual, int) and actual >= 0:
            with self.lock:
                entry[1] = actual

    def cooldown(self, seconds=60):
        with self.lock:
            self.blocked_until = max(self.blocked_until, self.clock() + seconds)


GROQ_BUDGET = UsageBudget()
