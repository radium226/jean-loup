"""Creates filesystems with their files, in a file and without mounting anything."""

from collections.abc import Mapping
from pathlib import Path, PurePosixPath

from radium226.jean_loup.system_builder.shell import capture, run


def create_fat(file_path: Path, label: str, files: Mapping[str, Path]) -> None:
    """Create a FAT32 filesystem. The keys are the paths inside of the files, or of the folders."""
    capture("mkfs.fat", "-F", "32", "-n", label, file_path)

    # From the root to the deepest ones
    folder_paths = {folder_path for path in files for folder_path in PurePosixPath(path).parents[:-1]}
    for folder_path in sorted(folder_paths):
        run("mmd", "-i", file_path, f"::/{folder_path}")

    for path, source_file_path in files.items():
        run("mcopy", "-s", "-i", file_path, source_file_path, f"::/{path}")


def create_ext4(file_path: Path, label: str, content_folder_path: Path, *options: str) -> None:
    run("mkfs.ext4", "-q", "-L", label, *options, "-d", content_folder_path, file_path)
