"""The pictures, and their thumbnails. The name of a file says everything about its picture."""

import errno
import shutil
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from io import BytesIO
from pathlib import Path

from PIL import Image

from radium226.jean_loup.app.common.files import write_file

# With "-" instead of ":" in the time, because the names are also in the addresses of the website
DATE_FORMAT = "%Y-%m-%dT%H-%M-%SZ"

THUMBNAIL_SIZE = (320, 320)

# What stays for the logs, the settings and the video
SMALLEST_FREE_SPACE = 100 * 1024 * 1024


class Intent(StrEnum):
    TIME_LAPSE = "time_lapse"
    AD_HOC = "ad_hoc"


class DiskFullError(Exception):
    """Nothing is deleted to make some space: the pictures stop."""


@dataclass(frozen=True)
class Picture:
    taken_at: datetime
    intent: Intent
    file_path: Path
    thumbnail_file_path: Path

    @property
    def id(self) -> str:
        return self.file_path.stem


class Pictures:
    def __init__(self, folder_path: Path) -> None:
        self.pictures_folder_path = folder_path / "pictures"
        self.thumbnails_folder_path = folder_path / "thumbnails"
        for path in (self.pictures_folder_path, self.thumbnails_folder_path):
            path.mkdir(parents=True, exist_ok=True)

    @property
    def free_space(self) -> int:
        return shutil.disk_usage(self.pictures_folder_path).free

    def check_free_space(self) -> None:
        if self.free_space < SMALLEST_FREE_SPACE:
            raise DiskFullError

    def add(self, content: bytes, taken_at: datetime, intent: Intent) -> Picture:
        """Keep a picture. Its thumbnail is written first, so that no picture is without any."""
        while (picture := self._describe(taken_at, intent)).file_path.exists():
            taken_at += timedelta(seconds=1)
        with _disk_full_errors():
            write_file(picture.thumbnail_file_path, _create_thumbnail(content))
            write_file(picture.file_path, content)
        return picture

    def list_all(self) -> list[Picture]:
        """Return all of them, from the oldest to the latest."""
        pictures = [_parse(path, self.thumbnails_folder_path) for path in self.pictures_folder_path.glob("[!.]*.jpg")]
        return sorted(pictures, key=lambda picture: picture.taken_at)

    def _describe(self, taken_at: datetime, intent: Intent) -> Picture:
        file_name = f"{taken_at.astimezone(UTC).strftime(DATE_FORMAT)}_{intent}.jpg"
        return _parse(self.pictures_folder_path / file_name, self.thumbnails_folder_path)


def _parse(file_path: Path, thumbnails_folder_path: Path) -> Picture:
    date, _, intent = file_path.stem.partition("_")
    return Picture(
        taken_at=datetime.strptime(date, DATE_FORMAT).replace(tzinfo=UTC),
        intent=Intent(intent),
        file_path=file_path,
        thumbnail_file_path=thumbnails_folder_path / file_path.name,
    )


def _create_thumbnail(content: bytes) -> bytes:
    with Image.open(BytesIO(content)) as image:
        # Much faster: the big picture is never completely decoded
        image.draft("RGB", THUMBNAIL_SIZE)
        image.thumbnail(THUMBNAIL_SIZE)
        output = BytesIO()
        image.save(output, "JPEG")
        return output.getvalue()


@contextmanager
def _disk_full_errors() -> Generator[None]:
    try:
        yield
    except OSError as error:
        if error.errno == errno.ENOSPC:
            raise DiskFullError from error
        raise
