"""The root filesystem: the packages of Arch Linux ARM, and how they are configured."""

from .build import build_rootfs

__all__ = ["build_rootfs"]
