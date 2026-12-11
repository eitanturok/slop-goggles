"""Hard spending guard. At $0.05/call, classifying every frame at 30 fps is ~$90/minute,
so every call goes through here."""
from __future__ import annotations

import threading
import time
from collections import deque


class BudgetExceeded(Exception):
    pass


class Budget:
    def __init__(self, session_cap_usd: float, max_calls_per_minute: int, clock=time.monotonic):
        self.cap = session_cap_usd
        self.cpm = max_calls_per_minute
        self.spent = 0.0
        self.calls = 0
        self._recent: deque[float] = deque()
        self._lock = threading.Lock()
        self._clock = clock

    def try_spend(self, usd: float) -> bool:
        """Reserve `usd`. Returns False (and spends nothing) if a limit would be hit."""
        with self._lock:
            now = self._clock()
            while self._recent and now - self._recent[0] > 60:
                self._recent.popleft()
            if self.spent + usd > self.cap + 1e-9:
                return False
            if len(self._recent) >= self.cpm:
                return False
            self.spent += usd
            self.calls += 1
            self._recent.append(now)
            return True

    def refund(self, usd: float) -> None:
        with self._lock:
            self.spent = max(0.0, self.spent - usd)

    def summary(self) -> str:
        return f"${self.spent:.2f} / ${self.cap:.2f} ({self.calls} calls)"
