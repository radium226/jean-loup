from pathlib import Path

from radium226.jean_loup.system_builder.shell import run

DEFAULT_DISK_SIZE = "8G"


def create_disk(disk_file_path: Path, backing_file_path: Path, size: str = DEFAULT_DISK_SIZE) -> None:
    """Create a disk which only contains what is different from another one, which is never changed."""
    backing_format = "raw" if backing_file_path.suffix == ".img" else "qcow2"
    run(
        *("qemu-img", "create", "-q"),
        *("-f", "qcow2"),
        *("-F", backing_format),
        *("-b", backing_file_path.absolute()),
        disk_file_path,
        size,
    )
