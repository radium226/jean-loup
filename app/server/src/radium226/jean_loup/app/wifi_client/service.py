import socket
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from threading import Condition, Lock

from radium226.jean_loup.app.common.varlink import ServiceError, is_disconnected
from radium226.jean_loup.app.common.wifi_card import (
    CommandFailedError,
    InvalidNameError,
    InvalidPasswordError,
    NoWifiCardError,
)
from radium226.jean_loup.app.wifi_client.connection import Connection, State

SERVICE_NAME = "WifiClient"

# In seconds. Nothing says when the address arrives, or when the caller leaves
WATCH_PERIOD = 2


class WifiClientService:
    def __init__(self, folder_path: Path) -> None:
        self.folder_path = folder_path
        self.connection: Connection | None = None
        self.lock = Lock()
        self.status_changed = Condition()

    def TurnOn(self, name: str, password: str) -> dict[str, object]:
        with self.lock, _errors_of_interface():
            # The current one is not stopped when the new password is refused
            connection = Connection(name, password, self.folder_path, self._notify)
            self._turn_off()
            self.connection = connection.start()
        self._notify()
        return {}

    def TurnOff(self) -> dict[str, object]:
        with self.lock, _errors_of_interface():
            self._turn_off()
        self._notify()
        return {}

    def GetStatus(self) -> dict[str, object]:
        with self.lock, _errors_of_interface():
            if self.connection is None or self.connection.state is State.OFF:
                return {"status": {"state": State.OFF.value}}
            return {
                "status": {
                    "state": self.connection.state.value,
                    "name": self.connection.name,
                    "address": self.connection.address,
                    "channel": self.connection.channel,
                }
            }

    def WatchStatus(self, _request: socket.socket) -> Generator[dict[str, object]]:
        last_status = None
        while not is_disconnected(_request):
            status = self.GetStatus()
            if status != last_status:
                yield status | {"_continues": True}
                last_status = status
            with self.status_changed:
                self.status_changed.wait(WATCH_PERIOD)

    def _turn_off(self) -> None:
        if self.connection is not None:
            self.connection.stop()
            self.connection = None

    def _notify(self) -> None:
        with self.status_changed:
            self.status_changed.notify_all()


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
        raise ServiceError(SERVICE_NAME, "WifiClientFailed", reason=str(error)) from error
