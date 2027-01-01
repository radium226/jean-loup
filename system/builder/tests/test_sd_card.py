import json
from dataclasses import replace
from pathlib import Path

import pytest

from radium226.jean_loup.system_builder.sd_card import Device, check_device
from radium226.jean_loup.system_builder.sd_card.device import parse_device
from radium226.jean_loup.system_builder.shell import BuildError

IMAGE_SIZE = 5_000_000_000
SD_CARD = Device(
    path=Path("/dev/sdb"),
    name="USB3.0 CRW -SD",
    size=128_000_000_000,
    is_disk=True,
    is_removable=True,
    partition_names=["BOOT", "ROOT"],
    mount_points=[],
)


def test_an_sd_card_is_accepted() -> None:
    check_device(SD_CARD, IMAGE_SIZE)


@pytest.mark.parametrize(
    "device",
    [
        pytest.param(replace(SD_CARD, is_disk=False), id="partition"),
        pytest.param(replace(SD_CARD, is_removable=False), id="disk of the computer"),
        pytest.param(replace(SD_CARD, mount_points=["/mnt"]), id="mounted"),
        pytest.param(replace(SD_CARD, size=0), id="reader without any card"),
    ],
)
def test_everything_else_is_refused(device: Device) -> None:
    with pytest.raises(BuildError):
        check_device(device, IMAGE_SIZE)


def test_the_mounted_volumes_are_found_inside_the_partitions() -> None:
    def volume(path: str, volume_type: str, mount_point: str | None, children: list[dict]) -> dict:
        return {
            "path": path,
            "type": volume_type,
            "size": SD_CARD.size,
            "rm": True,
            "vendor": "USB3.0  ",
            "model": "CRW -SD",
            "label": "ROOT",
            "partlabel": None,
            "mountpoints": [mount_point],
            "children": children,
        }

    encrypted = volume("/dev/mapper/secret", "crypt", "/mnt", [])
    disk = volume("/dev/sdb", "disk", None, [volume("/dev/sdb1", "part", None, [encrypted])])

    device = parse_device(json.dumps({"blockdevices": [disk]}))

    assert device == replace(SD_CARD, partition_names=["ROOT"], mount_points=["/mnt"])


def test_the_partitions_cannot_be_missed() -> None:
    # lsblk gives this without --tree: a mounted partition would not be seen
    flat_json = json.dumps({"blockdevices": [{"path": "/dev/sdb"}, {"path": "/dev/sdb1"}]})
    with pytest.raises(BuildError):
        parse_device(flat_json)
