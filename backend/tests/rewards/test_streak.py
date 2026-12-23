from datetime import date, timedelta

from app.modules.rewards.streak import calculate

TODAY = date(2026, 12, 23)


def ago(*days: int) -> list[date]:
    return [TODAY - timedelta(days=day) for day in days]


def test_no_activity() -> None:
    streak = calculate([], TODAY)
    assert (streak.current, streak.longest, streak.freezes) == (0, 0, 1)


def test_consecutive_days_count_until_today() -> None:
    streak = calculate(ago(2, 1, 0), TODAY)
    assert (streak.current, streak.is_done_today) == (3, True)


def test_the_streak_waits_for_today() -> None:
    streak = calculate(ago(2, 1), TODAY)
    assert (streak.current, streak.is_done_today, streak.freezes) == (2, False, 1)


def test_a_freeze_covers_one_missed_day() -> None:
    streak = calculate(ago(3, 2, 0), TODAY)
    assert (streak.current, streak.freezes, streak.frozen) == (3, 0, set(ago(1)))


def test_yesterday_can_be_frozen_before_today_is_done() -> None:
    streak = calculate(ago(3, 2), TODAY)
    assert (streak.current, streak.freezes, streak.is_done_today) == (2, 0, False)


def test_two_missed_days_are_too_many_for_one_freeze() -> None:
    assert calculate(ago(5, 4, 3), TODAY).current == 0
    streak = calculate(ago(5, 4, 3, 0), TODAY)
    # A freeze is not used when it cannot save the streak.
    assert (streak.current, streak.longest, streak.freezes) == (1, 3, 1)


def test_seven_days_earn_a_freeze_up_to_two() -> None:
    assert calculate(ago(*range(7)), TODAY).freezes == 2
    assert calculate(ago(*range(21)), TODAY).freezes == 2
