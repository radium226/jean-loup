"""Mounts which only last as long as a `with` block."""

from collections.abc import Generator, Mapping, Sequence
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


@contextmanager
def overlay_mounted(
    lower_folder_paths: Sequence[Path], upper_folder_path: Path, work_folder_path: Path, folder_path: Path
) -> Generator[None]:
    """Show several folders as only one. What is changed there is written in the upper one, and nowhere else.

    The first folder hides the files of the next ones. The work folder is for the kernel, on the same filesystem as the
    upper one.
    """
    options = {
        "lowerdir": _join(lower_folder_paths),
        "upperdir": upper_folder_path,
        "workdir": work_folder_path,
    }
    with mounted("overlay", folder_path, _format_overlay_options(options)):
        yield


@contextmanager
def read_only_overlay_mounted(lower_folder_paths: Sequence[Path], folder_path: Path) -> Generator[None]:
    """Show several folders as only one, which can't be changed."""
    with mounted("overlay", folder_path, _format_overlay_options({"lowerdir": _join(lower_folder_paths)})):
        yield


def _join(folder_paths: Sequence[Path]) -> str:
    return ":".join(map(str, folder_paths))


def _format_overlay_options(options: Mapping[str, str | Path]) -> str:
    # A user namespace can only write the extended attributes of the overlay with userxattr
    return ",".join([*(f"{name}={value}" for name, value in options.items()), "userxattr"])


def _unmount(path: Path) -> None:
    # Lazy, because what is mounted inside /sys can't be unmounted one by one in a user namespace
    run("umount", "--lazy", path)
