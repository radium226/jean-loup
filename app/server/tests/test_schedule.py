from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from radium226.jean_loup.app.controller.schedule import LastRun, TimeLapse, was_started_by_alarm

NOON = datetime(2026, 6, 15, 12, tzinfo=UTC)
DAY = timedelta(days=1)
MINUTE = timedelta(minutes=1)


@pytest.mark.parametrize(
    ("delay", "expected"),
    [
        (timedelta(0), True),
        (timedelta(seconds=75), True),  # The legacy application lost the picture after 60 seconds
        (9 * MINUTE, True),
        (11 * MINUTE, False),
        (12 * timedelta(hours=1), False),
        (-0.5 * MINUTE, True),  # The clocks are not exactly the same
        (-5 * MINUTE, False),
    ],
)
def test_the_alarm_starts_the_machine_when_it_has_just_rung(delay: timedelta, expected: bool) -> None:  # noqa: FBT001
    assert was_started_by_alarm(NOON + delay, NOON.time()) is expected


def test_the_alarm_can_ring_before_midnight() -> None:
    assert was_started_by_alarm(datetime(2026, 6, 16, 0, 2, tzinfo=UTC), time(23, 59))


def test_somebody_starts_the_machine_when_there_is_no_alarm() -> None:
    assert not was_started_by_alarm(NOON, None)


@pytest.mark.parametrize(
    ("on_at", "started_by_alarm", "expected"),
    [
        (NOON - DAY, False, True),
        (NOON - 4 * MINUTE, True, True),
        (NOON, False, False),  # The time-lapse has just been started, so the alarm will only ring the next day
        (NOON + MINUTE, False, False),  # It was already on
        (NOON + MINUTE, True, True),  # It has crashed
        (NOON + DAY, False, True),  # Its clock was wrong
    ],
)
def test_the_alarm_only_starts_a_machine_which_is_off(
    on_at: datetime,
    started_by_alarm: bool,  # noqa: FBT001
    expected: bool,  # noqa: FBT001
) -> None:
    last_run = LastRun(on_at, started_by_alarm)
    assert was_started_by_alarm(NOON + 5 * MINUTE, NOON.time(), last_run) is expected
    # Much later, it never is
    assert not was_started_by_alarm(NOON + 20 * MINUTE, NOON.time(), last_run)


def test_a_late_picture_is_still_due() -> None:
    time_lapse = TimeLapse(enabled=True, interval=DAY, next_picture_at=NOON)
    assert not time_lapse.is_picture_due(NOON - MINUTE)
    assert time_lapse.is_picture_due(NOON + timedelta(hours=8))


def test_nothing_is_due_when_the_time_lapse_is_disabled() -> None:
    assert not TimeLapse(enabled=False, interval=DAY, next_picture_at=NOON).is_picture_due(NOON + DAY)


@pytest.mark.parametrize(
    ("interval", "now", "expected"),
    [
        (DAY, NOON + 2 * MINUTE, NOON + DAY),  # Not two minutes later each day
        (timedelta(hours=25), NOON + 2 * MINUTE, NOON + timedelta(hours=25)),
        (DAY, NOON + 3 * DAY + MINUTE, NOON + 4 * DAY),  # Only one picture for all the ones which were missed
        (timedelta(hours=1), NOON + timedelta(hours=1), NOON + timedelta(hours=2)),
    ],
)
def test_the_next_picture_keeps_the_rhythm(interval: timedelta, now: datetime, expected: datetime) -> None:
    time_lapse = TimeLapse(enabled=True, interval=interval, next_picture_at=NOON)
    assert time_lapse.after_picture(now).next_picture_at == expected


def test_the_interval_is_the_same_when_the_hour_changes() -> None:
    before = datetime(2026, 10, 24, 12, tzinfo=ZoneInfo("Europe/Paris"))
    time_lapse = TimeLapse(enabled=True, interval=DAY, next_picture_at=before.astimezone(UTC))
    next_picture_at = time_lapse.after_picture(before.astimezone(UTC)).next_picture_at
    assert next_picture_at is not None
    assert next_picture_at - before.astimezone(UTC) == DAY


def test_the_machine_stays_on_when_the_next_picture_is_too_close() -> None:
    time_lapse = TimeLapse(enabled=True, interval=DAY, next_picture_at=NOON)
    assert time_lapse.can_power_off(NOON - timedelta(hours=1))
    assert not time_lapse.can_power_off(NOON - MINUTE)
