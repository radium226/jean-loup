import os
from pathlib import Path

from radium226.jean_loup.app.website.server import serve

serve(
    host=os.environ.get("JEAN_LOUP_WEBSITE_HOST", "::"),
    port=int(os.environ.get("JEAN_LOUP_WEBSITE_PORT", "80")),
    data_folder_path=Path(os.environ.get("JEAN_LOUP_DATA_FOLDER", "/data/app")),
)
