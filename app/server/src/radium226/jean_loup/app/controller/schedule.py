"""Decides when to take the pictures of the time-lapse, and when to power off. Nothing here has any side effect."""

from dataclasses import dataclass, replace
from datetime import datetime, time, timedelta

# The boot can be slow, and the machine can wait for the network or for a service
LONGEST_BOOT = timedelta(minutes=10)

# The clocks of the machine and of the PiSugar are never exactly the same
CLOCK_TOLERANCE = timedelta(minutes=1)

# If the next picture is closer, the machine waits for it. Otherwise, the alarm could ring while it's still
# powering off, and nothing would start it before the next day
SHORTEST_POWER_OFF = timedelta(minutes=3)


@dataclass(frozen=True)
class TimeLapse:
    enabled: bool = False
    interval: timedelta = timedelta(hours=24)
    next_picture_at: datetime | None = None

    def is_picture_due(self, now: datetime) -> bool:
        return self.enabled and self.next_picture_at is not None and self.next_picture_at <= now

    def after_picture(self, now: datetime) -> TimeLapse:
        """Return the time-lapse with the date of its next picture. The ones which were missed are skipped."""
        if self.next_picture_at is None:
            return replace(self, next_picture_at=now + self.interval)
        return replace(self, next_picture_at=first_date_after(now, self.next_picture_at, self.interval))

    def can_power_off(self, now: datetime) -> bool:
        if not self.enabled or self.next_picture_at is None:
            return True
        return self.next_picture_at - now > SHORTEST_POWER_OFF


def first_date_after(now: datetime, date: datetime, interval: timedelta) -> datetime:
    """Return the first date in the future, among the ones which are separated by the interval."""
    if date > now:
        return date
    return date + ((now - date) // interval + 1) * interval


@dataclass(frozen=True)
class LastRun:
    """The last time when the machine was on, as far as it knows."""

    on_at: datetime
    started_by_alarm: bool  # And it has not powered off since


def was_started_by_alarm(now: datetime, alarm_time: time | None, last_run: LastRun | None = None) -> bool:
    """Return whether the alarm of the PiSugar started the machine, or somebody did."""
    if alarm_time is None:
        return False
    last_alarm_at = last_alarm_before(now + CLOCK_TOLERANCE, alarm_time)
    if now - last_alarm_at >= LONGEST_BOOT:
        return False
    if last_run is None or last_run.on_at > now:
        return True  # Otherwise, its battery could soon be empty
    # If it was already on, the alarm has not started it. Unless it has crashed since
    return last_run.on_at < last_alarm_at or last_run.started_by_alarm


def last_alarm_before(date: datetime, alarm_time: time) -> datetime:
    """Return when the alarm has rung for the last time. It has no date: it's the same time every day."""
    last_alarm_at = datetime.combine(date.date(), alarm_time, tzinfo=date.tzinfo)
    return last_alarm_at if last_alarm_at <= date else last_alarm_at - timedelta(days=1)
