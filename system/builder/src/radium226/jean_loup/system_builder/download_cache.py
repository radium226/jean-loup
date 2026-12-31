"""The downloads, which are kept between the builds and shared by the worktrees."""

import hashlib
import shutil
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory

from radium226.jean_loup.system_builder.shell import BuildError, log, run


@dataclass(frozen=True)
class SourceArchive:
    """The source code of a program, as a compressed .tar file."""

    name: str
    url: str
    sha256: str

    @property
    def file_name(self) -> str:
        extension = "".join(PurePosixPath(self.url).suffixes[-2:])  # Like .tar.gz
        return f"{self.name}-{self.sha256[:12]}{extension}"

    def is_valid(self, file_path: Path) -> bool:
        if not file_path.is_file():
            return False
        with file_path.open("rb") as file:
            return hashlib.file_digest(file, "sha256").hexdigest() == self.sha256


@dataclass(frozen=True)
class DownloadCache:
    folder_path: Path

    @classmethod
    def create_empty(cls, folder_path: Path) -> "DownloadCache":
        """Forget what was downloaded there before."""
        shutil.rmtree(folder_path, ignore_errors=True)
        return cls(folder_path)

    @property
    def packages_folder_path(self) -> Path:
        return self.folder_path / "pacman"

    @property
    def packages_lock_file_path(self) -> Path:
        return self.folder_path / ".lock"

    def fetch_source(self, archive: SourceArchive) -> Path:
        """Return the file of an archive, which is only downloaded if it's not in the cache."""
        archive_file_path = self.folder_path / archive.file_name
        if not archive.is_valid(archive_file_path):
            self._download(archive, archive_file_path)
        return archive_file_path

    def extract_source(self, archive: SourceArchive, folder_path: Path) -> None:
        archive_file_path = self.fetch_source(archive)
        folder_path.mkdir(parents=True)
        run("tar", "-xf", archive_file_path, "--strip-components=1", "-C", folder_path)

    def _download(self, archive: SourceArchive, archive_file_path: Path) -> None:
        log(f"Downloading {archive.name}...")
        self.folder_path.mkdir(parents=True, exist_ok=True)
        # Without any lock: each download has its own folder, and the archive is only moved once it's complete
        with TemporaryDirectory(dir=self.folder_path, prefix=".download-") as download_folder_path:
            part_file_path = Path(download_folder_path) / archive.file_name
            run("curl", "-fsSL", "--retry", "3", "-o", part_file_path, archive.url)
            if not archive.is_valid(part_file_path):
                raise BuildError(f"The checksum of {archive.url} is wrong!")
            part_file_path.replace(archive_file_path)
