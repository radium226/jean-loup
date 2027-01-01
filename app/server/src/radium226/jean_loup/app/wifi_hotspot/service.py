from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

from radium226.jean_loup.app.common.varlink import ServiceError
from radium226.jean_loup.app.common.wifi_card import (
    CommandFailedError,
    InvalidNameError,
    InvalidPasswordError,
    NoWifiCardError,
)
from radium226.jean_loup.app.wifi_hotspot.access_point import ADDRESS, AccessPoint

SERVICE_NAME = "WifiHotspot"


class WifiHotspotService:
    def __init__(self, folder_path: Path) -> None:
        self.folder_path = folder_path
        self.access_point: AccessPoint | None = None
        self.lock = Lock()

    def TurnOn(self, name: str, password: str, channel: int | None) -> dict[str, object]:
        with self.lock, _errors_of_interface():
            # The one which is running is not stopped when the new password is refused
            access_point = AccessPoint(name, password, channel, self.folder_path)
            self._turn_off()
            self.access_point = access_point.start()
        return {}

    def TurnOff(self) -> dict[str, object]:
        with self.lock, _errors_of_interface():
            self._turn_off()
        return {}

    def GetStatus(self) -> dict[str, object]:
        with self.lock, _errors_of_interface():
            if self.access_point is None or not self.access_point.is_running:
                return {"status": {"state": "off"}}
            return {"status": {"state": "on", "name": self.access_point.name, "address": ADDRESS}}

    def ListDevices(self) -> dict[str, object]:
        with self.lock, _errors_of_interface():
            if self.access_point is None or not self.access_point.is_running:
                return {"devices": []}
            return {
                "devices": [
                    {"macAddress": device.mac_address, "address": device.address, "name": device.name}
                    for device in self.access_point.list_devices()
                ]
            }

    def _turn_off(self) -> None:
        if self.access_point is not None:
            self.access_point.stop()
            self.access_point = None


@contextmanager
def _errors_of_interface() -> Generator[None]:
    try:
        yield
    except NoWifiCardError as error:
        raise ServiceError(SERVICE_NAME, "NoWifiCard") from error
    except InvalidNameError as error:
        raise ServiceError(SERVICE_NAME, "InvalidName") from error
    except InvalidPasswordError as error:
        raise ServiceError(SERVICE_NAME, "InvalidPassword") from error
    except (CommandFailedError, OSError) as error:
        raise ServiceError(SERVICE_NAME, "WifiHotspotFailed", reason=str(error)) from error
