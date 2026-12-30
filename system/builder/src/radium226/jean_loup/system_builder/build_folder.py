from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from radium226.jean_loup.system_builder.slots import Slot


class Step(StrEnum):
    """The steps of the build, which can run in parallel."""

    U_BOOT = "u-boot"
    EFIBOOTGUARD = "efibootguard"
    ROOTFS = "rootfs"
    IMAGE = "image"


@dataclass(frozen=True)
class BuildFolder:
    """Where each step of the build writes its outputs, and finds the ones of the other steps."""

    path: Path

    def lock_file_path(self, step: Step) -> Path:
        """Protects the outputs of a step."""
        return self.path / "locks" / step

    def empty_cache_folder_path(self, step: Step) -> Path:
        """Replaces the cache of downloads when it must not be used."""
        return self.path / "no-cache" / step

    # U-Boot

    @property
    def u_boot_folder_path(self) -> Path:
        return self.path / "bootloaders/u-boot"

    @property
    def u_boot_file_path(self) -> Path:
        return self.u_boot_folder_path / "output/u-boot.bin"

    # EFI Boot Guard

    @property
    def efibootguard_folder_path(self) -> Path:
        return self.path / "bootloaders/efibootguard"

    @property
    def efibootguard_file_path(self) -> Path:
        return self.efibootguard_folder_path / "output/bootaa64.efi"

    @property
    def bg_setenv_file_path(self) -> Path:
        """Changes the configuration of EFI Boot Guard, from the system."""
        return self.efibootguard_folder_path / "output/bg_setenv"

    def slot_config_folder_path(self, slot: Slot) -> Path:
        """What EFI Boot Guard needs to boot the slot."""
        return self.efibootguard_folder_path / "output" / slot.config_partition_name

    # Root filesystem

    @property
    def pacman_folder_path(self) -> Path:
        """What pacman needs to install the packages from the host."""
        return self.path / "pacman"

    @property
    def rootfs_folder_path(self) -> Path:
        return self.path / "rootfs"

    @property
    def rootfs_ready_file_path(self) -> Path:
        """Only exists when the root filesystem is complete. mise can't watch all of its files."""
        return self.path / "rootfs.ready"

    @property
    def kernel_file_path(self) -> Path:
        return self.path / "boot/Image"

    @property
    def initramfs_file_path(self) -> Path:
        return self.path / "boot/initramfs.img"

    # Image

    @property
    def partitions_folder_path(self) -> Path:
        """The content of each partition, before they are put together in the image."""
        return self.path / "partitions"

    @property
    def image_file_path(self) -> Path:
        return self.path / "system.img"

    @property
    def disk_file_path(self) -> Path:
        """The disk of the machine which is started by hand: it contains what is different from the image."""
        return self.path / "disk.qcow2"
