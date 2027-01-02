"""What has happened, for the timeline of the website. Unlike the logs, it's kept, and it's not made for developers."""

import json
import logging
import os
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from threading import RLock

from radium226.jean_loup.app.common.dates import format_date, now, parse_date
from radium226.jean_loup.app.common.files import write_file

logger = logging.getLogger(__name__)

# About 4 months with one picture per hour, which makes 3 events each time. The older ones are deleted, but not at each
# new event, because the whole file is then written again
LARGEST_COUNT = 10_000
EXTRA_COUNT = 1_000


class EventKind(StrEnum):
    POWERED_ON = "powered_on"
    POWERED_OFF = "powered_off"
    STOPPED_UNEXPECTEDLY = "stopped_unexpectedly"
    PICTURE_TAKEN = "picture_taken"
    PICTURE_FAILED = "picture_failed"
    TIME_LAPSE_STARTED = "time_lapse_started"
    TIME_LAPSE_CHANGED = "time_lapse_changed"
    TIME_LAPSE_STOPPED = "time_lapse_stopped"
    WIFI_HOTSPOT_CHANGED = "wifi_hotspot_changed"
    WIFI_CLIENT_CHANGED = "wifi_client_changed"
    DEVICE_CONNECTED = "device_connected"  # To the hotspot
    DEVICE_DISCONNECTED = "device_disconnected"
    SSH_CONNECTED = "ssh_connected"
    SSH_DISCONNECTED = "ssh_disconnected"
    SETTINGS_IMPORTED = "settings_imported"
    VIDEO_MADE = "video_made"
    SYSTEM_UPGRADED = "system_upgraded"
    UPGRADE_CANCELLED = "upgrade_cancelled"
    PISUGAR_FAILED = "pisugar_failed"
    FIRMWARE_UPDATED = "firmware_updated"
    FIRMWARE_FAILED = "firmware_failed"


class Source(StrEnum):
    """Who has asked for it."""

    ALARM = "alarm"
    SOMEBODY = "somebody"  # With a button of the PiSugar, or by plugging the machine
    TIME_LAPSE = "time_lapse"
    BUTTON = "button"
    WEBSITE = "website"
    COMMAND = "command"


@dataclass(frozen=True)
class Event:
    id: int  # Always bigger than the previous one. The dates are not, because the clock can be wrong
    happened_at: datetime
    kind: EventKind
    details: Mapping[str, object] = field(default_factory=dict)


class Events:
    """One JSON object per line, so that adding an event doesn't write the other ones again."""

    def __init__(self, folder_path: Path) -> None:
        self.file_path = folder_path / "events.jsonl"
        self.lock = RLock()
        self.count = 0
        self.last_id = 0
        try:
            for event in self._read():
                self.count += 1
                self.last_id = max(self.last_id, event.id)
        except OSError:
            logger.exception("The events can't be read")

    def add(self, kind: EventKind, happened_at: datetime | None = None, **details: object) -> None:
        """Keep an event. When it's impossible, what the machine does still has to go on."""
        with self.lock:
            event = Event(
                id=self.last_id + 1,
                happened_at=happened_at or now(),
                kind=kind,
                details={name: value for name, value in details.items() if value is not None},
            )
            try:
                self._append(event)
                self.last_id = event.id
                self.count += 1
                if self.count >= LARGEST_COUNT + EXTRA_COUNT:
                    self._delete_oldest()
            except OSError as error:
                logger.warning("An event can't be kept (%s): %s", kind, error)

    def list_latest(self, limit: int, before: int | None = None) -> list[Event]:
        """Return the events from the latest to the oldest, and only the ones which are before the given one."""
        with self.lock:
            events = [event for event in self._read() if before is None or event.id < before]
        return events[: -limit - 1 : -1] if limit > 0 else []

    def list_last_boot(self) -> list[Event]:
        """Return what has happened since the last time when the machine was powered on, from the oldest."""
        events: list[Event] = []
        with self.lock:
            for event in self._read():
                if event.kind is EventKind.POWERED_ON:
                    events.clear()
                events.append(event)
        return events

    def _append(self, event: Event) -> None:
        line = _format(event)
        descriptor = os.open(self.file_path, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o644)
        with os.fdopen(descriptor, "r+b") as file:
            # The power may have been cut in the middle of the last line
            size = file.seek(0, os.SEEK_END)
            if size > 0:
                file.seek(size - 1)
                if file.read(1) != b"\n":
                    line = b"\n" + line
            file.write(line)
            file.flush()
            os.fsync(file.fileno())

    def _read(self) -> Iterator[Event]:
        if not self.file_path.exists():
            return
        with self.file_path.open("rb") as file:
            for line in file:
                event = _parse(line)
                if event is not None:
                    yield event

    def _delete_oldest(self) -> None:
        events = list(self._read())[-LARGEST_COUNT:]
        write_file(self.file_path, b"".join(_format(event) for event in events))
        self.count = len(events)


def _format(event: Event) -> bytes:
    content = {"id": event.id, "happenedAt": format_date(event.happened_at), "kind": event.kind, **event.details}
    return f"{json.dumps(content, ensure_ascii=False)}\n".encode()


def _parse(line: bytes) -> Event | None:
    """Return None when the line is damaged, or comes from a newer version."""
    try:
        content = json.loads(line)
        return Event(
            id=int(content.pop("id")),
            happened_at=parse_date(content.pop("happenedAt")),
            kind=EventKind(content.pop("kind")),
            details=content,
        )
    except ValueError, KeyError, TypeError, AttributeError:
        return None
