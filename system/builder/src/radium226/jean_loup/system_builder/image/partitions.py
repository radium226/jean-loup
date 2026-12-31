import json
from dataclasses import dataclass
from pathlib import Path

from radium226.jean_loup.system_builder.shell import capture, run

PARTITIONS_FILE_PATH = Path(__file__).with_name("partitions.sfdisk")

SECTOR_SIZE = 512  # In bytes, like the start and the size of the partitions


@dataclass(frozen=True)
class Partition:
    name: str
    start: int
    size: int


def create_partitions(image_file_path: Path) -> list[Partition]:
    """Write the partition table described by partitions.sfdisk, and return where the partitions are."""
    capture("sfdisk", "--quiet", image_file_path, stdin=PARTITIONS_FILE_PATH.read_text())
    return read_partitions(image_file_path)


def read_partitions(image_file_path: Path) -> list[Partition]:
    """Return where the partitions of an image are."""
    return parse_partitions(capture("sfdisk", "--json", image_file_path))


def parse_partitions(sfdisk_json: str) -> list[Partition]:
    return [
        Partition(
            name=partition["name"],
            start=partition["start"] * SECTOR_SIZE,
            size=partition["size"] * SECTOR_SIZE,
        )
        for partition in json.loads(sfdisk_json)["partitiontable"]["partitions"]
    ]


def copy_partition(partition_file_path: Path, image_file_path: Path, partition: Partition) -> None:
    """Copy the content of a partition to its place in the image, which stays a sparse file."""
    run(
        "dd",
        f"if={partition_file_path}",
        f"of={image_file_path}",
        "bs=1M",
        "oflag=seek_bytes",
        f"seek={partition.start}",
        "conv=notrunc,sparse",
        "status=none",
    )
