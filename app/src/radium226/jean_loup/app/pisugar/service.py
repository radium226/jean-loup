import socket
import time as clock
from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager
from datetime import time
from threading import Lock

from radium226.jean_loup.app.common.dates import format_date, parse_date
from radium226.jean_loup.app.common.varlink import ServiceError
from radium226.jean_loup.app.pisugar.pisugar3 import PiSugar3

SERVICE_NAME = "PiSugar"

BUTTON_PERIOD = 0.5  # In seconds. The PiSugar remembers the last gesture, but can't send it by itself


class PiSugarService:
    def __init__(self, connect: Callable[[], AbstractContextManager[PiSugar3]]) -> None:
        self.connect = connect
        self.lock = Lock()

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

    def WatchButton(self, _request: socket.socket) -> Generator[dict[str, object]]:
        while not _is_disconnected(_request):
            with self._pisugar() as pisugar:
                gesture = pisugar.read_gesture()
            if gesture is not None:
                yield {"button": {"gesture": gesture}, "_continues": True}
            clock.sleep(BUTTON_PERIOD)

    @contextmanager
    def _pisugar(self) -> Generator[PiSugar3]:
        try:
            with self.lock, self.connect() as pisugar:
                yield pisugar
        except (OSError, ValueError) as error:
            raise ServiceError(SERVICE_NAME, "NotResponding", reason=str(error)) from error


def _is_disconnected(client: socket.socket) -> bool:
    try:
        return client.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT) == b""
    except BlockingIOError:
        return False
    except OSError:
        return True
