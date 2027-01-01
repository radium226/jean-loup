from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from radium226.jean_loup.system_builder.machine_types import MachineType


class Step(StrEnum):
    """The steps of the build, which can run in parallel. The layers of the root filesystem have their own locks."""

    PACKAGE_CHROOT = "package-chroot"
    PACKAGE = "package"
    INSTALL_PACKAGES = "install-packages"
    INSTALL_APP = "install-app"
    IMAGE = "image"


@dataclass(frozen=True)
class BuildFolder:
    """Where each step of the build writes its outputs, and finds the ones of the other steps."""

    path: Path

    def of_machine(self, machine_type: MachineType) -> "BuildFolder":
        """Each type of machine has its own system."""
        return BuildFolder(self.path / machine_type.name)

    @staticmethod
    def mark_as_ready(ready_file_path: Path) -> None:
        """Tell mise that a step is complete. Its files are too numerous to be watched one by one."""
        ready_file_path.write_text(f"{datetime.now(UTC).isoformat()}\n")

    def lock_file_path(self, step: str) -> Path:
        """Protects the outputs of a step. The packages also have their own lock, with their name."""
        return self.locks_folder_path / step

    @property
    def locks_folder_path(self) -> Path:
        return self.path / "locks"

    def empty_cache_folder_path(self, name: str) -> Path:
        """Replaces the cache of downloads when it must not be used."""
        return self.path / "no-cache" / name

    @property
    def pacman_folder_path(self) -> Path:
        """What pacman needs to install the packages from the host."""
        return self.path / "pacman"

    # Packages

    @property
    def package_chroot_folder_path(self) -> Path:
        """The system where the packages are built. It's never changed: each package uses its own copy."""
        return self.path / "chroot"

    @property
    def package_chroot_ready_file_path(self) -> Path:
        return self.path / "chroot.ready"

    def package_work_folder_path(self, package_name: str) -> Path:
        return self.path / "work" / package_name

    def package_ready_file_path(self, package_name: str) -> Path:
        """Only exists when the package is in the repository, whatever its version is."""
        return self.path / f"{package_name}.ready"

    @property
    def repository_folder_path(self) -> Path:
        return self.path / "repository"

    # Root filesystem

    @property
    def rootfs_folder_path(self) -> Path:
        """Contains the layers, whose names are the ones of the Layer enum."""
        return self.path / "rootfs"

    def layer_folder_path(self, layer: str) -> Path:
        return self.rootfs_folder_path / layer

    def layer_overlay_folder_path(self, layer: str) -> Path:
        """Only for the kernel, when the layer is built."""
        return self.rootfs_folder_path / f"{layer}.overlay"

    def layer_ready_file_path(self, layer: str) -> Path:
        """Only exists when the layer is complete. mise can't watch all of its files."""
        return self.rootfs_folder_path / f"{layer}.ready"

    def layer_lock_file_path(self, layer: str) -> Path:
        return self.lock_file_path(f"rootfs-{layer}")

    @property
    def rootfs_mount_folder_path(self) -> Path:
        """Shows the layers as only one folder, but only for the build which has mounted them."""
        return self.rootfs_folder_path / "mounted"

    @property
    def boot_folder_path(self) -> Path:
        """What was in /boot: it's on other partitions than the root filesystem."""
        return self.path / "boot"

    @property
    def kernel_file_path(self) -> Path:
        return self.boot_folder_path / "Image"

    @property
    def initramfs_file_path(self) -> Path:
        return self.boot_folder_path / "initramfs.img"

    @property
    def overlays_folder_path(self) -> Path:
        """What can change the device tree."""
        return self.boot_folder_path / "overlays"

    def overlay_file_path(self, name: str) -> Path:
        return self.overlays_folder_path / f"{name}.dtbo"

    # Image

    @property
    def partitions_folder_path(self) -> Path:
        """The content of each partition, before they are put together in the image."""
        return self.path / "partitions"

    @property
    def image_file_path(self) -> Path:
        return self.path / "system.img"

    @property
    def u_boot_file_path(self) -> Path:
        """Next to the image, because QEMU starts it directly."""
        return self.path / "u-boot.bin"

    @property
    def device_tree_file_path(self) -> Path:
        """Given to U-Boot by QEMU, for the machines which need one."""
        return self.path / "device-tree.dtb"

    @property
    def disk_file_path(self) -> Path:
        """The disk of the machine which is started by hand: it contains what is different from the image."""
        return self.path / "disk.qcow2"
