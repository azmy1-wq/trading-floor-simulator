import pytest

from app.core import rate_limit
from app.core.errors import TooManyRequestsError
from app.core.rate_limit import RateLimit


def test_attempts_return_after_the_period(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 1000.0
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: now)
    limit = RateLimit(attempts=2, minutes=1)
    limit.count("a")
    now += 30
    limit.count("a")
    with pytest.raises(TooManyRequestsError) as error:
        limit.count("a")
    assert error.value.retry_after == 30
    limit.count("b")
    now += 30
    limit.count("a")


def test_old_callers_are_forgotten(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 1000.0
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: now)
    monkeypatch.setattr(rate_limit, "MAX_KEYS", 3)
    limit = RateLimit(attempts=1, minutes=1)
    for caller in "abc":
        limit.count(caller)
    now += 61
    limit.count("d")
    assert set(limit._times) == {"d"}
