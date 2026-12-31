"""The keys which are trusted by pacman, when it installs the packages from the host."""

import shutil
from pathlib import Path

from radium226.jean_loup.system_builder.shell import log, run

# See https://archlinuxarm.org/about/package-signing
ARCH_LINUX_ARM_KEY_ID = "68B3537F39A313B3E574D06777193F152BDBE6A6"
ARCH_LINUX_ARM_KEY_FILE_PATH = Path(__file__).with_name("archlinuxarm.gpg")


def create_keyring(folder_path: Path) -> None:
    """Trust the key of Arch Linux ARM. It's slow, so the keyring is kept between the builds."""
    ready_file_path = folder_path / ".ready"
    if ready_file_path.exists():
        return

    log("Setting up the Arch Linux ARM key...")
    _empty_folder(folder_path)
    pacman_key = ("pacman-key", "--gpgdir", folder_path)
    run(*pacman_key, "--init")
    run(*pacman_key, "--add", ARCH_LINUX_ARM_KEY_FILE_PATH)
    run(*pacman_key, "--lsign-key", ARCH_LINUX_ARM_KEY_ID)
    ready_file_path.touch()


def _empty_folder(folder_path: Path) -> None:
    """Remove what is in a folder, but not the folder itself, which can be a mount point."""
    for path in folder_path.iterdir():
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
