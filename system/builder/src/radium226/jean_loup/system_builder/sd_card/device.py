"""What lsblk knows about a disk."""

import json
from dataclasses import dataclass
from pathlib import Path

from radium226.jean_loup.system_builder.shell import BuildError, capture

COLUMNS = ("PATH", "TYPE", "SIZE", "RM", "VENDOR", "MODEL", "LABEL", "PARTLABEL", "MOUNTPOINTS")


@dataclass(frozen=True)
class Device:
    path: Path
    name: str
    size: int
    is_disk: bool
    is_removable: bool
    partition_names: list[str]
    mount_points: list[str]


def read_device(path: Path) -> Device:
    if not path.is_block_device():
        raise BuildError(f"{path} is not a disk!")
    # With --tree, because the partitions are not inside the disk otherwise
    return parse_device(capture("lsblk", "--json", "--bytes", "--tree=PATH", "--output", ",".join(COLUMNS), path))


def parse_device(lsblk_json: str) -> Device:
    disk, *others = json.loads(lsblk_json)["blockdevices"]
    if others:
        raise BuildError(f"lsblk doesn't say what {disk['path']} contains!")
    partitions = disk.get("children", [])
    return Device(
        path=Path(disk["path"]),
        name=" ".join(word.strip() for word in (disk["vendor"], disk["model"]) if word),
        size=disk["size"],
        is_disk=disk["type"] == "disk",
        is_removable=disk["rm"],
        partition_names=[partition["partlabel"] or partition["label"] or "?" for partition in partitions],
        mount_points=[mount_point for volume in _volumes(disk) for mount_point in volume["mountpoints"] if mount_point],
    )


def _volumes(volume: dict) -> list[dict]:
    """Return the disk, its partitions, and what they contain, like encrypted volumes."""
    return [volume, *(descendant for child in volume.get("children", []) for descendant in _volumes(child))]
