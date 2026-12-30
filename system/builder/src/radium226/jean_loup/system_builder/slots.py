"""The system is installed twice, in the slots A and B: one is running while the other one is upgraded."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Slot:
    name: str
    # EFI Boot Guard boots the slot which has the highest one
    initial_revision: int

    @property
    def system_partition_name(self) -> str:
        return f"system-{self.name}"

    @property
    def config_partition_name(self) -> str:
        """The partition which contains the kernel, and the configuration of EFI Boot Guard."""
        return f"config-{self.name}"

    @property
    def config_label(self) -> str:
        return self.config_partition_name.upper()


SLOTS = (
    Slot("a", initial_revision=2),
    Slot("b", initial_revision=1),
)
