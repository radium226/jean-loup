import os
from pathlib import Path

import pytest

from radium226.jean_loup.system_builder.image.build import IMAGE_SIZE
from radium226.jean_loup.system_builder.image.partitions import SECTOR_SIZE, add_mbr, create_partitions, read_partitions
from radium226.jean_loup.system_builder.image.settings import check_settings
from radium226.jean_loup.system_builder.shell import BuildError, capture
from radium226.jean_loup.system_builder.slots import SLOTS


def test_the_image_has_the_partitions_of_both_slots(tmp_path: Path) -> None:
    image_file_path = tmp_path / "system.img"
    with image_file_path.open("wb") as image_file:
        image_file.truncate(IMAGE_SIZE)

    partitions = {partition.name: partition for partition in create_partitions(image_file_path)}

    slot_partition_names = {name for slot in SLOTS for name in (slot.boot_partition_name, slot.system_partition_name)}
    assert partitions.keys() == {"efi", "settings", "data"} | slot_partition_names
    assert partitions["efi"].size == 64 * 1024 * 1024
    assert partitions["efi"].start == 1024 * 1024


def test_the_data_partition_is_the_last_one_because_it_is_expanded(tmp_path: Path) -> None:
    image_file_path = tmp_path / "system.img"
    with image_file_path.open("wb") as image_file:
        image_file.truncate(IMAGE_SIZE)
    assert create_partitions(image_file_path)[-1].name == "data"


def test_the_raspberry_pi_finds_the_first_partition_without_knowing_gpt(tmp_path: Path) -> None:
    image_file_path = tmp_path / "system.img"
    with image_file_path.open("wb") as image_file:
        image_file.truncate(IMAGE_SIZE)
    partitions = create_partitions(image_file_path)
    add_mbr(image_file_path, partitions[0])

    # The other programs still use GPT
    assert read_partitions(image_file_path) == partitions
    os.truncate(image_file_path, SECTOR_SIZE)
    assert "start=        2048, size=      131072, type=c" in capture("sfdisk", "--dump", image_file_path)


@pytest.mark.parametrize("content", ["{", None])
def test_invalid_or_missing_settings_are_refused(tmp_path: Path, content: str | None) -> None:
    settings_file_path = tmp_path / "settings.json"
    if content is not None:
        settings_file_path.write_text(content)
    with pytest.raises(BuildError):
        check_settings(settings_file_path)
