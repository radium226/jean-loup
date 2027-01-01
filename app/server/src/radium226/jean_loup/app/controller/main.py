import logging
import os
from pathlib import Path

from radium226.jean_loup.app.common.varlink import serve
from radium226.jean_loup.app.controller.clients import Camera, PiSugar, System, WifiClient, WifiHotspot
from radium226.jean_loup.app.controller.controller import Controller, Services
from radium226.jean_loup.app.controller.service import SERVICE_NAME, ControllerService
from radium226.jean_loup.app.controller.system_clock import SystemClock


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    controller = Controller(
        folder_path=Path(os.environ.get("JEAN_LOUP_DATA_FOLDER", "/data/app")),
        first_settings_file_path=Path(os.environ.get("JEAN_LOUP_FIRST_SETTINGS_FILE", "/settings/settings.json")),
        services=Services(Camera(), PiSugar(), WifiHotspot(), WifiClient(), System(), SystemClock()),
    )
    controller.start()
    serve(SERVICE_NAME, Path(__file__).parent, ControllerService(controller))
