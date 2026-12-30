from pathlib import Path

from radium226.jean_loup.system_builder.image.partitions import create_partitions
from radium226.jean_loup.system_builder.slots import SLOTS


def test_the_image_has_the_partitions_of_both_slots(tmp_path: Path) -> None:
    image_file_path = tmp_path / "system.img"
    with image_file_path.open("wb") as image_file:
        image_file.truncate(4900 * 1024 * 1024)

    partitions = {partition.name: partition for partition in create_partitions(image_file_path)}

    slot_partition_names = {name for slot in SLOTS for name in (slot.config_partition_name, slot.system_partition_name)}
    assert partitions.keys() == {"efi", "data"} | slot_partition_names
    assert partitions["efi"].size == 64 * 1024 * 1024
    assert partitions["efi"].start == 1024 * 1024
