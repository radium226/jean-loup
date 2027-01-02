import socket
import time as clock
from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager
from datetime import time
from threading import Lock

from radium226.jean_loup.app.common.dates import format_date, parse_date
from radium226.jean_loup.app.common.varlink import ServiceError, is_disconnected
from radium226.jean_loup.app.pisugar.firmware import FirmwareError, install_firmware, read_available_version
from radium226.jean_loup.app.pisugar.leds import Leds, Signal
from radium226.jean_loup.app.pisugar.pisugar3 import PiSugar3

SERVICE_NAME = "PiSugar"

# Just after its update, the PiSugar is still starting
VERSION_ATTEMPT_COUNT = 10
VERSION_RETRY_DELAY = 0.5  # In seconds

BUTTON_PERIOD = 0.2  # In seconds. The PiSugar remembers the last gesture, but can't send it by itself


class PiSugarService:
    def __init__(self, connect: Callable[[], AbstractContextManager[PiSugar3]]) -> None:
        self.connect = connect
        self.lock = Lock()
        self.leds = Leds(self._write_leds)
        self.is_updating = False
        self.update_progress = 0

    def GetStatus(self) -> dict[str, object]:
        with self._pisugar() as pisugar:
            alarm_time = pisugar.read_alarm()
            return {
                "now": format_date(pisugar.read_clock()),
                "batteryPercentage": pisugar.battery_percentage,
                "alarmTime": alarm_time.isoformat() if alarm_time else None,
            }

    def SetAlarm(self, time_: str) -> dict[str, object]:
        with self._pisugar() as pisugar:
            pisugar.write_alarm(time.fromisoformat(time_))
        return {}

    def DisableAlarm(self) -> dict[str, object]:
        with self._pisugar() as pisugar:
            pisugar.disable_alarm()
        return {}

    def SetClock(self, now: str) -> dict[str, object]:
        with self._pisugar() as pisugar:
            pisugar.write_clock(parse_date(now))
        return {}

    def ForgetGestures(self) -> dict[str, object]:
        with self._pisugar() as pisugar:
            pisugar.forget_gestures()
        return {}

    def WatchButton(self, _request: socket.socket) -> Generator[dict[str, object]]:
        # Only once somebody listens to them
        with self._pisugar() as pisugar:
            pisugar.enable_power_off_requests()
        while not is_disconnected(_request):
            with self._pisugar() as pisugar:
                gesture = pisugar.read_gesture()
            if gesture is not None:
                yield {"button": {"gesture": gesture}, "_continues": True}
            clock.sleep(BUTTON_PERIOD)

    def ShowSignal(self, signal: str) -> dict[str, object]:
        self.leds.show(Signal(signal))
        return {}

    def GetFirmware(self) -> dict[str, object]:
        reply: dict[str, object] = {"availableVersion": read_available_version(), "isPluggedIn": False}
        if self.is_updating:
            return reply | {"updateProgress": self.update_progress}
        with self._pisugar() as pisugar:
            return reply | {"installedVersion": pisugar.firmware_version, "isPluggedIn": pisugar.is_plugged_in}

    def UpdateFirmware(self) -> dict[str, object]:
        # Nothing else can use the PiSugar in the meantime
        with self.lock:
            self.update_progress, self.is_updating = 0, True
            try:
                install_firmware(self._show_update_progress)
                version = self._read_new_version()
            except (FirmwareError, OSError, ValueError) as error:
                raise ServiceError(SERVICE_NAME, "UpdateFailed", reason=str(error)) from error
            finally:
                self.is_updating = False
        return {"installedVersion": version}

    def _show_update_progress(self, progress: int) -> None:
        self.update_progress = progress

    def _read_new_version(self) -> str:
        for attempt in range(1, VERSION_ATTEMPT_COUNT + 1):
            try:
                with self.connect() as pisugar:
                    version = pisugar.firmware_version
                if version is not None:
                    return version
            except OSError, ValueError:
                if attempt == VERSION_ATTEMPT_COUNT:
                    raise
            clock.sleep(VERSION_RETRY_DELAY)
        raise FirmwareError("The PiSugar has not started its new firmware")

    def _write_leds(self, leds: int) -> None:
        with self._pisugar() as pisugar:
            pisugar.write_leds(leds)

    @contextmanager
    def _pisugar(self) -> Generator[PiSugar3]:
        # Without waiting for it, because it's long
        if self.is_updating:
            raise ServiceError(SERVICE_NAME, "NotResponding", reason="The firmware of the PiSugar is being updated")
        try:
            with self.lock, self.connect() as pisugar:
                yield pisugar
        except (OSError, ValueError) as error:
            raise ServiceError(SERVICE_NAME, "NotResponding", reason=str(error)) from error
