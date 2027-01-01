from pathlib import Path

from click import Path as PathType
from click import argument, command, confirm, echo, pass_obj

from radium226.jean_loup.system_builder import sd_card
from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.machine_types import RASPBERRY_PI
from radium226.jean_loup.system_builder.shell import BuildError

GIGABYTE = 1000**3  # Like on the packaging of the cards


@command("write-sd-card")
@argument("device_path", metavar="DEVICE", type=PathType(path_type=Path, exists=True, resolve_path=True))
@pass_obj
def write_sd_card(build_folder: BuildFolder, device_path: Path) -> None:
    """Write the image of the Raspberry Pi on an SD card, which is completely erased.

    DEVICE is the whole disk, like /dev/sdb. lsblk shows them.
    """
    image_file_path = build_folder.of_machine(RASPBERRY_PI).image_file_path
    if not image_file_path.exists():
        raise BuildError("The system is not built for the Raspberry Pi!")

    device = sd_card.read_device(device_path)
    sd_card.check_device(device, image_file_path.stat().st_size)

    echo(f"{device.path}: {device.name}, {device.size / GIGABYTE:.0f} GB")
    echo(f"Its partitions: {', '.join(device.partition_names) or 'none'}")
    confirm("Everything on it will be erased. Continue?", abort=True)
    sd_card.write_image(image_file_path, device)
