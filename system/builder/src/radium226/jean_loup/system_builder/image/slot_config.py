"""The configuration of each slot, which is read by EFI Boot Guard."""

import shutil
from pathlib import Path

from radium226.jean_loup.system_builder.arch_linux import api_filesystems
from radium226.jean_loup.system_builder.shell import run
from radium226.jean_loup.system_builder.slots import Slot


def kernel_arguments(slot: Slot) -> list[str]:
    return [
        f"root=PARTLABEL={slot.system_partition_name}",
        "rootfstype=ext4",
        "ro",
        "initrd=\\initramfs.img",
        "systemd.volatile=overlay",
        "systemd.gpt_auto=no",
        # The kernel keeps the watchdog happy until systemd opens it, but not forever
        "watchdog.open_timeout=60",
        "console=tty0",
        "console=ttyAMA0",
    ]


def write_slot_config(slot: Slot, rootfs_folder_path: Path, folder_path: Path) -> None:
    """Write the files of the config partition of the slot, with the bg_setenv of the root filesystem."""
    # /tmp is only mounted there for the time of the command, so the root filesystem doesn't change
    with api_filesystems(rootfs_folder_path):
        run(
            *("chroot", rootfs_folder_path, "bg_setenv", "--filepath=/tmp"),
            f"--revision={slot.initial_revision}",
            # EFI Boot Guard has no watchdog driver for ARM, and refuses to boot if the timeout is not 0
            "--watchdog=0",
            f"--kernel=C:{slot.config_label}:Image",
            f"--args={' '.join(kernel_arguments(slot))}",
        )
        folder_path.mkdir()
        shutil.copy(rootfs_folder_path / "tmp/BGENV.DAT", folder_path)
    # How EFI Boot Guard finds the partition of the kernel
    (folder_path / "EFILABEL").write_text(slot.config_label, encoding="utf-16-le")
