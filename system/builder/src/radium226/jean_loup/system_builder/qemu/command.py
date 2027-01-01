from pathlib import Path

from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.machine_types import RASPBERRY_PI, MachineType


def qemu_command(
    machine_type: MachineType,
    build_folder: BuildFolder,
    disk_file_path: Path,
    website_port: int | None = None,
) -> list[str]:
    """Return the command of a machine whose serial console is the terminal.

    The image is locked until the machine stops, because its disk only contains what is different from it. QEMU also
    locks files, but not the one which is behind a SD card.

    The website of the application can be opened from this computer, with the given port.
    """
    website = "" if website_port is None else f",hostfwd=tcp:127.0.0.1:{website_port}-:80"
    network = f"user,id=network{website}"
    # What is removed in the machine is also removed from the disk, so that it stays small
    disk = f"format=qcow2,file={disk_file_path},discard=unmap,detect-zeroes=unmap"
    machine_options = _raspberry_pi_options if machine_type is RASPBERRY_PI else _generic_options
    return [
        *("flock", "--shared", "--no-fork", str(build_folder.image_file_path)),
        "qemu-system-aarch64",
        *machine_options(build_folder, disk),
        *("-netdev", network),
        *("-action", "watchdog=reset"),
        "-nographic",
    ]


def _generic_options(build_folder: BuildFolder, disk: str) -> list[str]:
    """Return a machine which doesn't exist, with the CPU, the cores and the memory of the Raspberry Pi Zero 2 W."""
    return [
        *("-machine", "virt"),
        *("-cpu", "cortex-a53"),
        *("-smp", "4"),
        *("-m", "512M"),
        *("-bios", str(build_folder.u_boot_file_path)),
        *("-device", "sbsa-gwdt"),
        *("-drive", f"if=virtio,{disk}"),
        *("-device", "virtio-gpu-pci"),
        *("-device", "virtio-net-pci,netdev=network"),
    ]


def _raspberry_pi_options(build_folder: BuildFolder, disk: str) -> list[str]:
    """Return a Raspberry Pi 3A+: it's the closest one to the Zero 2 W, which QEMU doesn't have.

    QEMU starts U-Boot and gives it the device tree, like the firmware does on the real one.
    """
    return [
        *("-machine", "raspi3ap"),
        *("-kernel", str(build_folder.u_boot_file_path)),
        *("-dtb", str(build_folder.device_tree_file_path)),
        *("-drive", f"if=sd,{disk}"),
        *("-device", "usb-net,netdev=network"),
    ]
