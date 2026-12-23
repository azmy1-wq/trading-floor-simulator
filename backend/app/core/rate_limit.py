"""Limits on repeated attempts, kept in memory because the API is one process."""

import math
import time
from collections import deque
from threading import Lock

from app.core.errors import TooManyRequestsError

# Above this number of callers, the ones whose attempts are all old are forgotten.
MAX_KEYS = 10_000


class RateLimit:
    """At most `attempts` per caller in any period of `minutes`."""

    def __init__(self, attempts: int, minutes: int) -> None:
        self._attempts = attempts
        self._seconds = minutes * 60
        self._times: dict[str, deque[float]] = {}
        self._lock = Lock()

    def count(self, caller: str) -> None:
        """Count an attempt before doing its work, so that simultaneous ones count too."""
        now = time.monotonic()
        with self._lock:
            if len(self._times) >= MAX_KEYS:
                self._forget_old(now)
            times = self._times.setdefault(caller, deque())
            while times and times[0] <= now - self._seconds:
                times.popleft()
            if len(times) >= self._attempts:
                raise TooManyRequestsError(math.ceil(times[0] + self._seconds - now))
            times.append(now)

    def forgive(self, caller: str) -> None:
        """Take back the last attempt: it was legitimate."""
        with self._lock:
            if times := self._times.get(caller):
                times.pop()

    def clear(self) -> None:
        with self._lock:
            self._times.clear()

    def _forget_old(self, now: float) -> None:
        limit = now - self._seconds
        self._times = {
            key: times for key, times in self._times.items() if times and times[-1] > limit
        }
