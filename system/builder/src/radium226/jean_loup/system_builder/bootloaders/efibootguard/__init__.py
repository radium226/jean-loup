"""EFI Boot Guard chooses the slot, and goes back to the other one when an upgrade doesn't boot."""

from .build import build_efibootguard

__all__ = ["build_efibootguard"]
