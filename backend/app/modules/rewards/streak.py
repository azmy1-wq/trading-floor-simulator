"""Learning streaks, calculated from the days of activity. No database here."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta

# A freeze protects the streak on one missed day. Everybody starts with one.
FIRST_FREEZES = 1
MAX_FREEZES = 2
DAYS_FOR_A_FREEZE = 7


@dataclass
class Streak:
    current: int = 0
    longest: int = 0
    freezes: int = FIRST_FREEZES
    # Missed days that a freeze has covered.
    frozen: set[date] = field(default_factory=set)
    is_done_today: bool = False


def _cover(streak: Streak, last: date, missed: int) -> bool:
    """Use freezes for the missed days. False when there are not enough of them."""
    if missed > streak.freezes:
        return False
    streak.freezes -= missed
    streak.frozen |= {last + timedelta(days=day) for day in range(1, missed + 1)}
    return True


def calculate(days: Iterable[date], today: date) -> Streak:
    streak = Streak()
    last: date | None = None
    for day in sorted(set(days)):
        if last is not None and _cover(streak, last, (day - last).days - 1):
            streak.current += 1
        else:
            streak.current = 1
        streak.longest = max(streak.longest, streak.current)
        if streak.current % DAYS_FOR_A_FREEZE == 0:
            streak.freezes = min(MAX_FREEZES, streak.freezes + 1)
        last = day
    if last is not None:
        streak.is_done_today = last >= today
        # Today is not missed yet.
        missed = max(0, (today - last).days - 1)
        if not _cover(streak, last, missed):
            streak.current = 0
    return streak
