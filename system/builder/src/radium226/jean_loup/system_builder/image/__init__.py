"""The disk image, which is written on the disk of a machine to install the system."""

from .build import build_image
from .settings import write_settings

__all__ = ["build_image", "write_settings"]
