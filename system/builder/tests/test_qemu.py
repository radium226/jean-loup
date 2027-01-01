from pathlib import Path

import pytest

from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.machine_types import MACHINE_TYPES, QEMU, RASPBERRY_PI, MachineType
from radium226.jean_loup.system_builder.qemu import qemu_command

BUILD_FOLDER = BuildFolder(Path("/build"))
DISK_FILE_PATH = Path("/build/disk.qcow2")


def option(command: list[str], name: str) -> str:
    return command[command.index(name) + 1]


@pytest.mark.parametrize("machine_type", MACHINE_TYPES.values(), ids=MACHINE_TYPES)
def test_every_machine_has_its_disk_its_website_and_its_watchdog(machine_type: MachineType) -> None:
    command = qemu_command(machine_type, BUILD_FOLDER, DISK_FILE_PATH, website_port=8080)
    assert option(command, "--no-fork") == "/build/system.img"  # Locked while the machine runs
    assert "qemu-system-aarch64" in command
    assert "file=/build/disk.qcow2" in option(command, "-drive").split(",")
    assert "hostfwd=tcp:127.0.0.1:8080-:80" in option(command, "-netdev").split(",")
    assert option(command, "-action") == "watchdog=reset"


def test_the_generic_machine_starts_u_boot_and_has_a_watchdog() -> None:
    command = qemu_command(QEMU, BUILD_FOLDER, DISK_FILE_PATH)
    assert option(command, "-bios") == "/build/u-boot.bin"
    assert "sbsa-gwdt" in command


def test_the_raspberry_pi_gives_its_device_tree_to_u_boot() -> None:
    command = qemu_command(RASPBERRY_PI, BUILD_FOLDER, DISK_FILE_PATH)
    assert option(command, "-kernel") == "/build/u-boot.bin"
    assert option(command, "-dtb") == "/build/device-tree.dtb"
