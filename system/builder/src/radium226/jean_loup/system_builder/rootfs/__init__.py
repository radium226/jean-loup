"""The root filesystem: the packages of Arch Linux ARM, and their customization."""

from .build import build_rootfs

__all__ = ["build_rootfs"]
