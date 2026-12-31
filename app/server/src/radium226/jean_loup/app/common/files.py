import os
from pathlib import Path


def write_file(file_path: Path, content: bytes, mode: int = 0o644) -> None:
    """Write a file which is either complete or missing, even if the power is cut."""
    part_file_path = file_path.with_name(f".{file_path.name}.part")
    descriptor = os.open(part_file_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(descriptor, "wb") as part_file:
        part_file.write(content)
        part_file.flush()
        os.fsync(part_file.fileno())
    publish_file(part_file_path, file_path)


def publish_file(part_file_path: Path, file_path: Path) -> None:
    """Give its real name to a file, once its content is on the disk."""
    part_file_path.replace(file_path)
    folder_descriptor = os.open(file_path.parent, os.O_RDONLY)
    try:
        os.fsync(folder_descriptor)
    finally:
        os.close(folder_descriptor)
