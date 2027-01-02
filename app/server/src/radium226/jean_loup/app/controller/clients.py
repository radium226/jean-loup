"""The other services, as the controller sees them. When one of them fails, it's always a ServiceFailedError."""

import os
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, time
from pathlib import Path
from typing import Any

import varlink

from radium226.jean_loup.app.common.dates import format_date, parse_date
from radium226.jean_loup.app.common.varlink import connect, connect_to_socket, error_name, error_reason
from radium226.jean_loup.app.controller.settings import NetworkSettings

# There is nothing in the one of the tests: otherwise, they could power off the computer
SYSTEMD_FOLDER_PATH = Path(os.environ.get("JEAN_LOUP_SYSTEMD_FOLDER", "/run/systemd"))


class ServiceFailedError(Exception):
    def __init__(self, name: str, reason: str) -> None:
        super().__init__(reason)
        self.name = name


class Camera:
    TIMEOUT = 90  # A bit more than the one of the service itself

    def is_connected(self) -> bool:
        with _call("Camera", self.TIMEOUT) as camera:
            return camera.GetStatus()["isConnected"]

    def take_picture(self) -> bytes:
        with _call("Camera", self.TIMEOUT) as camera:
            return Path(camera.TakePicture()["path"]).read_bytes()


@dataclass(frozen=True)
class PiSugarStatus:
    now: datetime
    battery_percentage: int
    alarm_time: time | None


class PiSugar:
    TIMEOUT = 10

    def get_status(self) -> PiSugarStatus:
        with _call("PiSugar", self.TIMEOUT) as pisugar:
            status = pisugar.GetStatus()
        alarm_time = status.get("alarmTime")
        return PiSugarStatus(
            now=parse_date(status["now"]),
            battery_percentage=status["batteryPercentage"],
            alarm_time=time.fromisoformat(alarm_time) if alarm_time else None,
        )

    def set_alarm(self, date: datetime | None) -> None:
        with _call("PiSugar", self.TIMEOUT) as pisugar:
            if date is None:
                pisugar.DisableAlarm()
            else:
                pisugar.SetAlarm(f"{date:%H:%M:%S}")

    def set_clock(self, now: datetime) -> None:
        with _call("PiSugar", self.TIMEOUT) as pisugar:
            pisugar.SetClock(format_date(now))

    def forget_gestures(self) -> None:
        with _call("PiSugar", self.TIMEOUT) as pisugar:
            pisugar.ForgetGestures()

    def show_signal(self, signal: str) -> None:
        with _call("PiSugar", self.TIMEOUT) as pisugar:
            pisugar.ShowSignal(signal)

    def watch_button(self) -> Generator[str]:
        """Give each gesture, until the service stops or fails."""
        with _call("PiSugar", timeout=None) as pisugar:
            for reply in pisugar.WatchButton(_more=True):
                yield reply["button"]["gesture"]


@dataclass(frozen=True)
class Device:
    """Something which is connected to the hotspot, like a phone."""

    mac_address: str
    address: str | None
    name: str | None


class WifiHotspot:
    TIMEOUT = 60

    def turn_on(self, network: NetworkSettings, channel: int | None) -> None:
        with _call("WifiHotspot", self.TIMEOUT) as wifi_hotspot:
            wifi_hotspot.TurnOn(network.name, network.password, channel)

    def turn_off(self) -> None:
        with _call("WifiHotspot", self.TIMEOUT) as wifi_hotspot:
            wifi_hotspot.TurnOff()

    def list_devices(self) -> list[Device]:
        with _call("WifiHotspot", self.TIMEOUT) as wifi_hotspot:
            devices = wifi_hotspot.ListDevices()["devices"]
        return [Device(device["macAddress"], device.get("address"), device.get("name")) for device in devices]


@dataclass(frozen=True)
class WifiClientStatus:
    state: str = "off"
    address: str | None = None
    channel: int | None = None


class WifiClient:
    TIMEOUT = 60

    def turn_on(self, network: NetworkSettings) -> None:
        with _call("WifiClient", self.TIMEOUT) as wifi_client:
            wifi_client.TurnOn(network.name, network.password)

    def turn_off(self) -> None:
        with _call("WifiClient", self.TIMEOUT) as wifi_client:
            wifi_client.TurnOff()

    def watch_status(self) -> Generator[WifiClientStatus]:
        """Give the current status, then each new one, until the service stops or fails."""
        with _call("WifiClient", timeout=None) as wifi_client:
            for reply in wifi_client.WatchStatus(_more=True):
                status = reply["status"]
                yield WifiClientStatus(status["state"], status.get("address"), status.get("channel"))


class System:
    """systemd, which also uses varlink."""

    TIMEOUT = 20

    def power_off(self) -> None:
        with _errors(), self._connect("io.systemd.Shutdown") as shutdown:
            shutdown.PowerOff()

    def is_booting(self) -> bool:
        with _errors(), self._connect("io.systemd.Manager") as manager:
            return manager.Describe()["runtime"]["SystemState"] in {"initializing", "starting"}

    @contextmanager
    def _connect(self, interface: str) -> Generator[Any]:
        with connect_to_socket(SYSTEMD_FOLDER_PATH / interface, interface, self.TIMEOUT) as methods:
            yield methods


@contextmanager
def _call(service_name: str, timeout: float | None) -> Generator[Any]:
    with _errors(), connect(service_name, timeout) as methods:
        yield methods


@contextmanager
def _errors() -> Generator[None]:
    try:
        yield
    except varlink.VarlinkError as error:
        raise ServiceFailedError(error_name(error), error_reason(error)) from error
    except (OSError, EOFError) as error:
        raise ServiceFailedError("NotRunning", str(error) or type(error).__name__) from error
