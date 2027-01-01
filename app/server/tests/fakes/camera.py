"""Draws the picture of a plant which grows.

It fails when there is a file named broken, and there is no camera when there is one named unplugged.
"""

import sys
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image, ImageDraw

from radium226.jean_loup.app import camera
from radium226.jean_loup.app.camera.service import SERVICE_NAME
from radium226.jean_loup.app.common.varlink import ServiceError, serve


class FakeCameraService:
    def __init__(self, folder_path: Path) -> None:
        self.folder_path = folder_path
        self.count = 0

    def GetStatus(self) -> dict[str, bool]:
        return {"isConnected": not (self.folder_path / "unplugged").exists()}

    def TakePicture(self) -> dict[str, str]:
        if (self.folder_path / "broken").exists():
            raise ServiceError(SERVICE_NAME, "CameraFailed", reason="The camera is broken")
        self.count += 1
        file_path = self.folder_path / "picture.jpg"
        draw_plant(self.count, datetime.now(UTC)).save(file_path)
        return {"path": str(file_path)}


def draw_plant(age: int, date: datetime) -> Image.Image:
    image = Image.new("RGB", (1280, 960), "#dcecf2")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 780, 1280, 960), fill="#b58a5e")
    draw.polygon([(510, 650), (770, 650), (730, 850), (550, 850)], fill="#c8643c")
    height = min(60 * age, 560)
    draw.line((640, 650, 640, 650 - height), fill="#4a7c39", width=14)
    for index in range(height // 60):
        y = 640 - 60 * index
        side = 1 if index % 2 else -1
        x = 640 + side * 150
        draw.ellipse((min(640, x), y - 60, max(640, x), y), fill="#5d9c47")
    draw.text((20, 20), f"{date:%Y-%m-%d %H:%M:%S} UTC", fill="#444444", font_size=32)
    return image


if __name__ == "__main__":
    serve(SERVICE_NAME, Path(str(camera.__file__)).parent, FakeCameraService(Path(sys.argv[1])))
