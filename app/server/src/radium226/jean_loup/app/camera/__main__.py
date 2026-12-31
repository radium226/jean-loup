import os
from pathlib import Path

from radium226.jean_loup.app.camera.service import SERVICE_NAME, CameraService
from radium226.jean_loup.app.common.varlink import serve

serve(SERVICE_NAME, Path(__file__).parent, CameraService(Path(os.environ["RUNTIME_DIRECTORY"])))
