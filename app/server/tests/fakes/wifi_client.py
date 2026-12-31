"""Finds all the networks at once, on the same channel. Only the password "wrong-password" is refused."""

import json
import socket
import sys
import time
from collections.abc import Generator
from pathlib import Path

from radium226.jean_loup.app import wifi_client
from radium226.jean_loup.app.common.varlink import is_disconnected, serve
from radium226.jean_loup.app.wifi_client.service import SERVICE_NAME

CHANNEL = 11
WATCH_PERIOD = 0.2  # In seconds


class FakeWifiClientService:
    def __init__(self, folder_path: Path) -> None:
        self.file_path = folder_path / "wifi-client.json"

    def TurnOn(self, name: str, password: str) -> dict[str, object]:
        self.file_path.write_text(json.dumps({"name": name, "password": password}))
        return {}

    def TurnOff(self) -> dict[str, object]:
        self.file_path.unlink(missing_ok=True)
        return {}

    def GetStatus(self) -> dict[str, object]:
        if not self.file_path.exists():
            return {"status": {"state": "off"}}
        network = json.loads(self.file_path.read_text())
        status = {"name": network["name"], "channel": CHANNEL}
        if network["password"] == "wrong-password":  # noqa: S105
            return {"status": status | {"state": "wrong_password"}}
        return {"status": status | {"state": "connected", "address": "192.168.1.50"}}

    def WatchStatus(self, _request: socket.socket) -> Generator[dict[str, object]]:
        last_status = None
        while not is_disconnected(_request):
            status = self.GetStatus()
            if status != last_status:
                yield status | {"_continues": True}
                last_status = status
            time.sleep(WATCH_PERIOD)


if __name__ == "__main__":
    serve(SERVICE_NAME, Path(str(wifi_client.__file__)).parent, FakeWifiClientService(Path(sys.argv[1])))
