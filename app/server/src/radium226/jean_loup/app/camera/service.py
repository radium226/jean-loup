import time
from pathlib import Path
from threading import Lock

from radium226.jean_loup.app.camera.rpicam import CameraFailedError, NoCameraError, take_picture
from radium226.jean_loup.app.camera.sensor import Sensor
from radium226.jean_loup.app.common.varlink import ServiceError

SERVICE_NAME = "Camera"

# In seconds, after the camera is plugged: udev has to give its devices to this service
READY_DELAY = 1


class CameraService:
    def __init__(self, folder_path: Path) -> None:
        self.file_path = folder_path / "picture.jpg"
        self.lock = Lock()
        self.sensor = Sensor()

    def GetStatus(self) -> dict[str, bool]:
        self.sensor.connect()
        return {"isConnected": self.sensor.is_connected}

    def TakePicture(self) -> dict[str, str]:
        with self.lock:
            if self.sensor.connect():
                time.sleep(READY_DELAY)
            try:
                take_picture(self.file_path)
            except NoCameraError as error:
                raise ServiceError(SERVICE_NAME, "NoCamera") from error
            except CameraFailedError as error:
                raise ServiceError(SERVICE_NAME, "CameraFailed", reason=str(error)) from error
        return {"path": str(self.file_path)}
