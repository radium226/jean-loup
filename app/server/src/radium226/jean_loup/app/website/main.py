from pathlib import Path

from click import command, option

from radium226.jean_loup.app.common.options import FOLDER
from radium226.jean_loup.app.website.server import serve


@command(context_settings={"show_default": True})
@option("--host", "hosts", envvar="JEAN_LOUP_WEBSITE_HOSTS", multiple=True, default=["::"], help="Can be repeated.")
@option("--port", envvar="JEAN_LOUP_WEBSITE_PORT", type=int, default=80)
@option("--data-folder", envvar="JEAN_LOUP_DATA_FOLDER", type=FOLDER, default="/data/app")
def main(hosts: tuple[str, ...], port: int, data_folder: Path) -> None:
    """Show the pictures, and change the settings."""
    serve(hosts=list(hosts), port=port, data_folder_path=data_folder)
