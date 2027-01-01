from pathlib import Path

from click import command, option

from radium226.jean_loup.app.camera.service import SERVICE_NAME, CameraService
from radium226.jean_loup.app.common.logs import configure_logs
from radium226.jean_loup.app.common.options import FOLDER
from radium226.jean_loup.app.common.varlink import serve


@command()
@option("--runtime-folder", envvar="RUNTIME_DIRECTORY", type=FOLDER, required=True, help="Where the pictures are.")
def main(runtime_folder: Path) -> None:
    """Take the pictures."""
    configure_logs()
    serve(SERVICE_NAME, Path(__file__).parent, CameraService(runtime_folder))
