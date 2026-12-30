from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BuildFolder:
    """Where each step of the build writes its outputs, and finds the ones of the other steps."""

    path: Path

    @property
    def u_boot_file_path(self) -> Path:
        return self.path / "bootloaders/u-boot/output/u-boot.bin"

    @property
    def image_file_path(self) -> Path:
        return self.path / "system.img"

    @property
    def disk_file_path(self) -> Path:
        """The disk of the machine which is started by hand: it contains what is different from the image."""
        return self.path / "disk.qcow2"
