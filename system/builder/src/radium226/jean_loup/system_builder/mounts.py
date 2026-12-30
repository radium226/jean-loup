"""Mounts which only last as long as a `with` block."""

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from radium226.jean_loup.system_builder.shell import run


@contextmanager
def mounted(filesystem: str, folder_path: Path, options: str) -> Generator[None]:
    """Mount a filesystem of the kernel, like tmpfs."""
    run("mount", "-t", filesystem, "-o", options, filesystem, folder_path)
    try:
        yield
    finally:
        _unmount(folder_path)


@contextmanager
def bind_mounted(source_path: Path, target_path: Path) -> Generator[None]:
    """Make a file or a folder also available somewhere else, with everything which is mounted inside."""
    run("mount", "--rbind", source_path, target_path)
    try:
        yield
    finally:
        _unmount(target_path)


def _unmount(path: Path) -> None:
    # Lazy, because what is mounted inside /sys can't be unmounted one by one in a user namespace
    run("umount", "--lazy", path)
