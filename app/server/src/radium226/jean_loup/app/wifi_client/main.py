from pathlib import Path

from click import command, option

from radium226.jean_loup.app.common.options import FOLDER
from radium226.jean_loup.app.common.varlink import serve
from radium226.jean_loup.app.wifi_client.service import SERVICE_NAME, WifiClientService


@command()
@option("--runtime-folder", envvar="RUNTIME_DIRECTORY", type=FOLDER, required=True, help="For a temporary file.")
def main(runtime_folder: Path) -> None:
    """Join a Wi-Fi network."""
    service = WifiClientService(runtime_folder)
    try:
        serve(SERVICE_NAME, Path(__file__).parent, service)
    finally:
        service.TurnOff()
