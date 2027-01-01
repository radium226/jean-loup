import json
import struct
from dataclasses import dataclass
from pathlib import Path

from radium226.jean_loup.system_builder.shell import capture, run

PARTITIONS_FILE_PATH = Path(__file__).with_name("partitions.sfdisk")

SECTOR_SIZE = 512  # In bytes, like the start and the size of the partitions

MBR_ENTRIES_OFFSET = 446
FAT32_MBR_TYPE = 0x0C
GPT_MBR_TYPE = 0xEE


@dataclass(frozen=True)
class Partition:
    name: str
    start: int
    size: int


def create_partitions(image_file_path: Path) -> list[Partition]:
    """Write the partition table described by partitions.sfdisk, and return where the partitions are."""
    capture("sfdisk", "--quiet", image_file_path, stdin=PARTITIONS_FILE_PATH.read_text())
    return read_partitions(image_file_path)


def add_mbr(image_file_path: Path, partition: Partition) -> None:
    """Also describe a partition in the old format (MBR), for the chip of the Raspberry Pi, which may not know GPT.

    The other programs still use GPT, thanks to the second entry, which covers what is before the partition.
    """
    entries = [
        _mbr_entry(FAT32_MBR_TYPE, partition.start, partition.size),
        _mbr_entry(GPT_MBR_TYPE, SECTOR_SIZE, partition.start - SECTOR_SIZE),
    ]
    with image_file_path.open("r+b") as image_file:
        image_file.seek(MBR_ENTRIES_OFFSET)
        image_file.write(b"".join(entries))


def _mbr_entry(partition_type: int, start: int, size: int) -> bytes:
    not_bootable = 0
    # The position in cylinders, heads and sectors, which nobody uses anymore
    no_position = b"\xfe\xff\xff"
    return struct.pack(
        "<B3sB3sII",
        not_bootable,
        no_position,
        partition_type,
        no_position,
        start // SECTOR_SIZE,
        size // SECTOR_SIZE,
    )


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
