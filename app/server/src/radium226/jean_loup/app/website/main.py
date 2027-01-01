import os
from pathlib import Path

from radium226.jean_loup.app.website.server import serve


def main() -> None:
    serve(
        hosts=os.environ.get("JEAN_LOUP_WEBSITE_HOSTS", "::").split(),
        port=int(os.environ.get("JEAN_LOUP_WEBSITE_PORT", "80")),
        data_folder_path=Path(os.environ.get("JEAN_LOUP_DATA_FOLDER", "/data/app")),
    )
