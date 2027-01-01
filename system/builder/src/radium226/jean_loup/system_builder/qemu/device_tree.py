"""The device tree of the Raspberry Pi. On the real one, the firmware prepares it, as config.txt asks."""

from pathlib import Path

from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.machine_types import MachineType
from radium226.jean_loup.system_builder.shell import run

MISSING_DEVICES_FILE_PATH = Path(__file__).with_name("missing-devices.dtso")


def write_device_tree(machine_type: MachineType, build_folder: BuildFolder) -> None:
    """Apply the overlays, then remove what QEMU doesn't simulate. Some machines don't need any."""
    if machine_type.device_tree_file_name is None:
        return
    missing_devices_file_path = build_folder.boot_folder_path / "missing-devices.dtbo"
    run("dtc", "-q", "-@", "-I", "dts", "-O", "dtb", "-o", missing_devices_file_path, MISSING_DEVICES_FILE_PATH)
    run(
        "fdtoverlay",
        *("-i", build_folder.boot_folder_path / machine_type.device_tree_file_name),
        *("-o", build_folder.device_tree_file_path),
        *(build_folder.overlay_file_path(name) for name in machine_type.device_tree_overlay_names),
        missing_devices_file_path,
    )
