import json
import sys
from pathlib import Path

from radium226.jean_loup.app import wifi_hotspot
from radium226.jean_loup.app.common.varlink import serve
from radium226.jean_loup.app.wifi_hotspot.service import SERVICE_NAME

DEVICES = [
    {"macAddress": "02:00:00:00:01:00", "address": "10.42.0.101", "name": "Pixel-9"},
    {"macAddress": "02:00:00:00:02:00", "address": "10.42.0.102"},
    {"macAddress": "02:00:00:00:03:00"},
]


class FakeWifiHotspotService:
    def __init__(self, folder_path: Path) -> None:
        self.file_path = folder_path / "wifi-hotspot.json"

    def TurnOn(self, name: str, password: str, channel: int | None) -> dict[str, object]:
        self.file_path.write_text(json.dumps({"name": name, "password": password, "channel": channel}))
        return {}

    def TurnOff(self) -> dict[str, object]:
        self.file_path.unlink(missing_ok=True)
        return {}

    def GetStatus(self) -> dict[str, object]:
        if not self.file_path.exists():
            return {"status": {"state": "off"}}
        name = json.loads(self.file_path.read_text())["name"]
        return {"status": {"state": "on", "name": name, "address": "10.42.0.1"}}

    def ListDevices(self) -> dict[str, object]:
        return {"devices": DEVICES if self.file_path.exists() else []}


if __name__ == "__main__":
    serve(SERVICE_NAME, Path(str(wifi_hotspot.__file__)).parent, FakeWifiHotspotService(Path(sys.argv[1])))
