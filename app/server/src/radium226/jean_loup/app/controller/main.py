from pathlib import Path

from click import command, option

from radium226.jean_loup.app.common.logs import configure_logs
from radium226.jean_loup.app.common.options import FILE, FOLDER
from radium226.jean_loup.app.common.varlink import serve
from radium226.jean_loup.app.controller.clients import Camera, PiSugar, System, WifiClient, WifiHotspot
from radium226.jean_loup.app.controller.controller import Controller, Services
from radium226.jean_loup.app.controller.service import SERVICE_NAME, ControllerService
from radium226.jean_loup.app.controller.system_clock import SystemClock


@command(context_settings={"show_default": True})
@option("--data-folder", envvar="JEAN_LOUP_DATA_FOLDER", type=FOLDER, default="/data/app")
@option("--first-settings-file", envvar="JEAN_LOUP_FIRST_SETTINGS_FILE", type=FILE, default="/settings/settings.json")
def main(data_folder: Path, first_settings_file: Path) -> None:
    """Decide what the other services do, and when."""
    configure_logs()
    controller = Controller(
        folder_path=data_folder,
        first_settings_file_path=first_settings_file,
        services=Services(Camera(), PiSugar(), WifiHotspot(), WifiClient(), System(), SystemClock()),
    )
    controller.start()
    try:
        serve(SERVICE_NAME, Path(__file__).parent, ControllerService(controller))
    finally:
        controller.stop()
