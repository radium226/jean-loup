"""The packages which are built here, as a repository from which pacman can install them."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from radium226.jean_loup.system_builder.locks import exclusive_lock
from radium226.jean_loup.system_builder.shell import run

# Same as in pacman.conf
REPOSITORY_NAME = "jean-loup"


@dataclass(frozen=True)
class Repository:
    folder_path: Path

    @property
    def lock_file_path(self) -> Path:
        return self.folder_path / ".lock"

    @property
    def database_file_path(self) -> Path:
        return self.folder_path / f"{REPOSITORY_NAME}.db.tar.gz"

    def create(self) -> None:
        """Create an empty repository, unless it already exists: pacman fails if there is none."""
        with exclusive_lock(self.lock_file_path):
            if not self.database_file_path.exists():
                run("repo-add", "--quiet", self.database_file_path)

    def add(self, package_file_paths: Sequence[Path]) -> None:
        """Add packages, and remove their previous versions."""
        with exclusive_lock(self.lock_file_path):
            run("cp", "--force", *package_file_paths, self.folder_path)
            added_file_paths = [self.folder_path / file_path.name for file_path in package_file_paths]
            run("repo-add", "--quiet", "--remove", self.database_file_path, *added_file_paths)
