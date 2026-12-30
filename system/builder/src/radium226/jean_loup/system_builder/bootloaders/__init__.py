"""The programs which start before the kernel.

They are cross-compiled on the host, which is faster than emulating ARM."""

from .efibootguard import build_efibootguard
from .u_boot import build_u_boot

__all__ = [
    "build_efibootguard",
    "build_u_boot",
]
