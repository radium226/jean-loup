"""The video of the time-lapse. It's kept until there is a new picture, because it's slow to make."""

import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path

from radium226.jean_loup.app.common.files import publish_file
from radium226.jean_loup.app.controller.pictures import Picture

PICTURES_PER_SECOND = 4
HEIGHT = 720


class VideoFailedError(Exception):
    pass


class Videos:
    def __init__(self, folder_path: Path) -> None:
        self.folder_path = folder_path / "videos"
        self.folder_path.mkdir(parents=True, exist_ok=True)

    def is_up_to_date(self, pictures: Sequence[Picture]) -> bool:
        return self._file_path_of(pictures).exists()

    def generate(self, pictures: Sequence[Picture]) -> Path:
        file_path = self._file_path_of(pictures)
        if not self.is_up_to_date(pictures):
            part_file_path = self.folder_path / ".video.part"
            _run_ffmpeg(pictures, part_file_path)
            for old_file_path in self.folder_path.glob("[!.]*.mp4"):
                old_file_path.unlink()
            publish_file(part_file_path, file_path)
        return file_path

    def _file_path_of(self, pictures: Sequence[Picture]) -> Path:
        # A picture is never changed or removed, so the last one says if the video is up to date
        return self.folder_path / f"{pictures[-1].id}.mp4"


def _run_ffmpeg(pictures: Sequence[Picture], output_file_path: Path) -> None:
    command = [
        "ffmpeg",
        *("-hide_banner", "-loglevel", "error", "-y"),
        *("-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(PICTURES_PER_SECOND), "-i", "pipe:0"),
        # Never bigger than the pictures, and the size has to be even
        *("-vf", f"scale=-2:'trunc(min({HEIGHT},ih)/2)*2',format=yuv420p"),
        *("-c:v", "libx264", "-preset", "veryfast"),
        # So that the website can start the video before its end is downloaded
        *("-movflags", "+faststart"),
        *("-f", "mp4", output_file_path),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE) as process:
        if process.stdin is None or process.stderr is None:
            raise VideoFailedError
        try:
            with process.stdin:
                for picture in pictures:
                    with picture.file_path.open("rb") as picture_file:
                        shutil.copyfileobj(picture_file, process.stdin)
        except BrokenPipeError:
            pass  # ffmpeg says why in its errors
        errors = process.stderr.read().decode(errors="replace").strip()
    if process.returncode != 0:
        raise VideoFailedError(errors or f"ffmpeg has failed ({process.returncode})")
