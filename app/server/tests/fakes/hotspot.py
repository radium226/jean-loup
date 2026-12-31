import json
import sys
from pathlib import Path

from radium226.jean_loup.app import hotspot
from radium226.jean_loup.app.common.varlink import serve
from radium226.jean_loup.app.hotspot.service import SERVICE_NAME


class FakeHotspotService:
    def __init__(self, folder_path: Path) -> None:
        self.file_path = folder_path / "hotspot.json"

    def Start(self, name: str, password: str) -> dict[str, object]:
        self.file_path.write_text(json.dumps({"name": name, "password": password}))
        return {}

    def Stop(self) -> dict[str, object]:
        self.file_path.unlink(missing_ok=True)
        return {}

    def GetStatus(self) -> dict[str, object]:
        if not self.file_path.exists():
            return {"running": False, "name": None, "address": None, "clientCount": 0}
        name = json.loads(self.file_path.read_text())["name"]
        return {"running": True, "name": name, "address": "10.42.0.1", "clientCount": 1}


if __name__ == "__main__":
    serve(SERVICE_NAME, Path(str(hotspot.__file__)).parent, FakeHotspotService(Path(sys.argv[1])))
