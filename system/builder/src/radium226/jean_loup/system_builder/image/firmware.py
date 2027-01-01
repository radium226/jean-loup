"""What the firmware of the Raspberry Pi needs on the first partition to start U-Boot."""

from pathlib import Path

from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.machine_types import MachineType

CONFIG_FILE_PATH = Path(__file__).with_name("config.txt")


def firmware_files(machine_type: MachineType, build_folder: BuildFolder) -> dict[str, Path]:
    """Return the files and the folders to copy, with their paths on the partition. QEMU doesn't need any."""
    if not machine_type.firmware_file_names:
        return {}
    boot_file_names = [*machine_type.firmware_file_names]
    if machine_type.device_tree_file_name is not None:
        boot_file_names.append(machine_type.device_tree_file_name)
    return {
        "config.txt": CONFIG_FILE_PATH,
        "u-boot.bin": build_folder.u_boot_file_path,
        "overlays": build_folder.overlays_folder_path,
        **{name: build_folder.boot_folder_path / name for name in boot_file_names},
    }
