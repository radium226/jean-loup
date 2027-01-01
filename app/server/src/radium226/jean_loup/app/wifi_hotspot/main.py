import os
from pathlib import Path

from radium226.jean_loup.app.common.varlink import serve
from radium226.jean_loup.app.wifi_hotspot.service import SERVICE_NAME, WifiHotspotService


def main() -> None:
    service = WifiHotspotService(Path(os.environ["RUNTIME_DIRECTORY"]))
    try:
        serve(SERVICE_NAME, Path(__file__).parent, service)
    finally:
        service.TurnOff()
