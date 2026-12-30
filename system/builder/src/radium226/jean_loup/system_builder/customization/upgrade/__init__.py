"""Upgrades the packages in the other slot, and goes back to the old one if it doesn't boot."""

from pathlib import Path

from pyinfra.api.deploy import deploy
from pyinfra.operations import files, server

from radium226.jean_loup.system_builder.customization.operations import copy_file

FOLDER_PATH = Path(__file__).parent


@deploy("Upgrade")
def customize_upgrade(bg_setenv_file_path: str) -> None:
    _install_bg_setenv(Path(bg_setenv_file_path))
    _install_upgrade()
    _install_confirmation()


def _install_bg_setenv(bg_setenv_file_path: Path) -> None:
    copy_file(bg_setenv_file_path, "/usr/local/bin/bg_setenv", mode="755")
    files.link(
        name="Create bg_printenv, which is the same program",
        path="/usr/local/bin/bg_printenv",
        target="bg_setenv",
    )


def _install_upgrade() -> None:
    copy_file(FOLDER_PATH / "bin/upgrade-system", "/usr/local/bin/upgrade-system", mode="755")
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
