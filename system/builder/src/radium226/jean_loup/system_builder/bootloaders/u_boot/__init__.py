"""U-Boot is the first program which runs: it starts the watchdog, then EFI Boot Guard."""

from .build import build_u_boot

__all__ = ["build_u_boot"]
