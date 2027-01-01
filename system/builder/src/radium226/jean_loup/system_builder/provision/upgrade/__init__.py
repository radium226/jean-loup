"""Upgrades the packages in the other slot, and goes back to the old one if it doesn't boot."""

from pathlib import Path

from pyinfra.api.deploy import deploy
from pyinfra.operations import files, server

from radium226.jean_loup.system_builder.machine_types import MachineType
from radium226.jean_loup.system_builder.provision.operations import copy_file, write_file

FOLDER_PATH = Path(__file__).parent


@deploy("Upgrade")
def provision_upgrade(machine_type: MachineType) -> None:
    _install_upgrade(machine_type)
    _install_confirmation()


def _install_upgrade(machine_type: MachineType) -> None:
    copy_file(FOLDER_PATH / "bin/upgrade-system", "/usr/local/bin/upgrade-system", mode="755")
    write_file(f"KERNEL_FILE_NAME={machine_type.kernel_file_name}\n", "/etc/upgrade-system.conf")
    # Each machine generates its own keyring, because it contains a private key
    files.link(
        name="Keep the keyring of pacman in /data",
        path="/etc/pacman.d/gnupg",
        target="/data/system/pacman/gnupg",
    )


def _install_confirmation() -> None:
    """Confirm the new slot, or go back to the old one."""
    copy_file(FOLDER_PATH / "bin/confirm-upgrade", "/usr/local/lib/jean-loup/confirm-upgrade", mode="755")
    copy_file(FOLDER_PATH / "confirm-upgrade.service", "/etc/systemd/system/confirm-upgrade.service")
    server.shell(
        name="Enable the confirmation of the upgrades",
        commands="systemctl enable confirm-upgrade.service",
    )
    # Same thing when the boot is stuck in the initramfs
    copy_file(FOLDER_PATH / "initramfs-timeout.service", "/etc/systemd/system/initramfs-timeout.service")
    copy_file(FOLDER_PATH / "initramfs-timeout.initcpio", "/etc/initcpio/install/initramfs-timeout")
