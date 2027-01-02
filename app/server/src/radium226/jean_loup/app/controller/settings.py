"""The settings, the date of the next picture, and the last time when the machine was on."""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field, replace
from datetime import timedelta
from pathlib import Path
from typing import Any

from radium226.jean_loup.app.common.dates import format_date, parse_date
from radium226.jean_loup.app.common.files import write_file
from radium226.jean_loup.app.controller.schedule import LastRun, TimeLapse


@dataclass(frozen=True)
class NetworkSettings:
    """A Wi-Fi network: the one that the machine creates, or the one that it joins."""

    enabled: bool = False
    name: str = ""
    password: str = field(default="", repr=False)


@dataclass(frozen=True)
class Settings:
    time_lapse: TimeLapse = field(default_factory=TimeLapse)
    wifi_hotspot: NetworkSettings = NetworkSettings(name="Jean-Loup")
    wifi_client: NetworkSettings = NetworkSettings()


class SettingsStore:
    """Only the date of the next picture changes often, so it has its own file."""

    def __init__(self, folder_path: Path) -> None:
        self.settings_file_path = folder_path / "settings.json"
        self.schedule_file_path = folder_path / "schedule.json"
        self.imported_file_path = folder_path / "imported-settings.sha256"
        self.last_run_file_path = folder_path / "last-run.json"
        self.last_upgrade_file_path = folder_path / "last-upgrade"

    def load(self) -> Settings:
        settings = _read_json(self.settings_file_path)
        next_picture_at = _read_json(self.schedule_file_path).get("nextPictureAt")
        time_lapse = settings.get("timeLapse", {})
        return Settings(
            time_lapse=TimeLapse(
                enabled=time_lapse.get("enabled", TimeLapse.enabled),
                interval=_parse_interval(time_lapse),
                next_picture_at=parse_date(next_picture_at) if next_picture_at else None,
            ),
            wifi_hotspot=_parse_network(settings.get("wifiHotspot", {}), Settings.wifi_hotspot),
            wifi_client=_parse_network(settings.get("wifiClient", {}), Settings.wifi_client),
        )

    def save(self, settings: Settings) -> None:
        # First, because a time-lapse without any next picture would never take one
        self.save_schedule(settings.time_lapse)
        content = {
            "timeLapse": {
                "enabled": settings.time_lapse.enabled,
                "intervalInMinutes": settings.time_lapse.interval // timedelta(minutes=1),
            },
            "wifiHotspot": asdict(settings.wifi_hotspot),
            "wifiClient": asdict(settings.wifi_client),
        }
        write_file(self.settings_file_path, _format_json(content), mode=0o600)

    def save_schedule(self, time_lapse: TimeLapse) -> None:
        next_picture_at = time_lapse.next_picture_at
        content = {"nextPictureAt": format_date(next_picture_at) if next_picture_at else None}
        write_file(self.schedule_file_path, _format_json(content))

    def load_last_run(self) -> LastRun | None:
        """Return None the first time, or when it can't be read."""
        try:
            last_run = _read_json(self.last_run_file_path)
            return LastRun(parse_date(last_run["onAt"]), last_run["startedByAlarm"])
        except OSError, ValueError, KeyError, TypeError:
            return None

    def save_last_run(self, last_run: LastRun) -> None:
        content = {"onAt": format_date(last_run.on_at), "startedByAlarm": last_run.started_by_alarm}
        write_file(self.last_run_file_path, _format_json(content))

    def load_last_upgrade(self) -> str | None:
        """Return the last upgrade which is already in the events."""
        return self.last_upgrade_file_path.read_text() if self.last_upgrade_file_path.exists() else None

    def save_last_upgrade(self, revision: str) -> None:
        write_file(self.last_upgrade_file_path, revision.encode())

    def read_first_settings(self, file_path: Path) -> Settings | None:
        """Return the settings of the settings partition, or None when they are missing or were already imported.

        What they don't contain doesn't change.
        """
        try:
            content = file_path.read_bytes()
        except FileNotFoundError:
            return None
        if self._read_imported_digest() == _digest(content):
            return None
        first_settings = json.loads(content)
        settings = self.load()
        time_lapse = {
            "enabled": settings.time_lapse.enabled,
            "intervalInMinutes": settings.time_lapse.interval // timedelta(minutes=1),
        } | first_settings.get("timeLapse", {})
        return Settings(
            time_lapse=TimeLapse(
                enabled=time_lapse["enabled"],
                interval=_parse_interval(time_lapse),
                next_picture_at=settings.time_lapse.next_picture_at,
            ),
            wifi_hotspot=_parse_first_network(
                first_settings.get("wifiHotspot"), settings.wifi_hotspot, Settings.wifi_hotspot
            ),
            wifi_client=_parse_first_network(
                first_settings.get("wifiClient"), settings.wifi_client, Settings.wifi_client
            ),
        )

    def mark_as_imported(self, file_path: Path) -> None:
        """Remember the settings of the settings partition, so that a reboot doesn't undo the next changes."""
        write_file(self.imported_file_path, _digest(file_path.read_bytes()).encode())

    def _read_imported_digest(self) -> str | None:
        return self.imported_file_path.read_text() if self.imported_file_path.exists() else None


def _parse_interval(time_lapse: Mapping[str, Any]) -> timedelta:
    minutes = time_lapse.get("intervalInMinutes")
    return TimeLapse.interval if minutes is None else timedelta(minutes=minutes)


def _parse_network(network: Mapping[str, Any], default: NetworkSettings) -> NetworkSettings:
    return replace(default, **{name: network[name] for name in ("enabled", "name", "password") if name in network})


def _parse_first_network(
    network: Mapping[str, Any] | None, current: NetworkSettings, default: NetworkSettings
) -> NetworkSettings:
    # Somebody who gives a password wants the network
    return _parse_network({"enabled": True, **network}, default) if network else current


def _read_json(file_path: Path) -> dict[str, Any]:
    return json.loads(file_path.read_bytes()) if file_path.exists() else {}


def _format_json(content: Mapping[str, object]) -> bytes:
    return f"{json.dumps(content, indent=4)}\n".encode()


def _digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
