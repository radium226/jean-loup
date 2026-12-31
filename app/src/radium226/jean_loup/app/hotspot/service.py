from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

from radium226.jean_loup.app.common.varlink import ServiceError
from radium226.jean_loup.app.hotspot.access_point import (
    ADDRESS,
    AccessPoint,
    HotspotFailedError,
    InvalidPasswordError,
    NoWifiError,
)

SERVICE_NAME = "Hotspot"


class HotspotService:
    def __init__(self, folder_path: Path) -> None:
        self.folder_path = folder_path
        self.access_point: AccessPoint | None = None
        self.lock = Lock()

    def Start(self, name: str, password: str) -> dict[str, object]:
        with self.lock, _errors_of_interface():
            # The one which is running is not stopped when the new password is refused
            access_point = AccessPoint(name, password, self.folder_path)
            self._stop()
            self.access_point = access_point.start()
        return {}

    def Stop(self) -> dict[str, object]:
        with self.lock, _errors_of_interface():
            self._stop()
        return {}

    def GetStatus(self) -> dict[str, object]:
        with self.lock, _errors_of_interface():
            if self.access_point is None or not self.access_point.is_running:
                return {"running": False, "name": None, "address": None, "clientCount": 0}
            return {
                "running": True,
                "name": self.access_point.name,
                "address": ADDRESS,
                "clientCount": self.access_point.client_count,
            }

    def _stop(self) -> None:
        if self.access_point is not None:
            self.access_point.stop()
            self.access_point = None


@contextmanager
def _errors_of_interface() -> Generator[None]:
    try:
        yield
    except NoWifiError as error:
        raise ServiceError(SERVICE_NAME, "NoWifi") from error
    except InvalidPasswordError as error:
        raise ServiceError(SERVICE_NAME, "InvalidPassword") from error
    except (HotspotFailedError, OSError) as error:
        raise ServiceError(SERVICE_NAME, "HotspotFailed", reason=str(error)) from error
