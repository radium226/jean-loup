import os
import shutil
from pathlib import Path

from radium226.jean_loup.system_builder.build_folder import BuildFolder, Step
from radium226.jean_loup.system_builder.image.filesystems import create_ext4, create_fat
from radium226.jean_loup.system_builder.image.firmware import firmware_files
from radium226.jean_loup.system_builder.image.partitions import add_mbr, copy_partition, create_partitions
from radium226.jean_loup.system_builder.image.settings import (
    SETTINGS_FILE_NAME,
    SETTINGS_PARTITION_NAME,
    check_settings,
)
from radium226.jean_loup.system_builder.image.slot_config import write_slot_config
from radium226.jean_loup.system_builder.locks import exclusive_lock
from radium226.jean_loup.system_builder.machine_types import MachineType
from radium226.jean_loup.system_builder.qemu import write_device_tree
from radium226.jean_loup.system_builder.rootfs import mounted_rootfs
from radium226.jean_loup.system_builder.shell import log
from radium226.jean_loup.system_builder.slots import SLOTS, Slot

IMAGE_SIZE = 4964 * 1024 * 1024

# Where its package installs it, in the root filesystem
EFIBOOTGUARD_PATH = "usr/lib/efibootguard/efibootguardaa64.efi"

# What the system expects to find in /data
DATA_FOLDER_NAMES = ("app", "system", "system/journal")


def build_image(machine_type: MachineType, build_folder: BuildFolder, settings_file_path: Path) -> None:
    """Assemble the disk image. It has to run in a namespace, because its files belong to several users.

    Without any settings, their partition is empty.
    """
    if settings_file_path.exists():
        check_settings(settings_file_path)
    with (
        mounted_rootfs(build_folder) as rootfs_folder_path,
        exclusive_lock(build_folder.lock_file_path(Step.IMAGE)),
    ):
        log("Building the disk image...")
        partitions_folder_path = build_folder.partitions_folder_path
        shutil.rmtree(partitions_folder_path, ignore_errors=True)
        partitions_folder_path.mkdir()
        build_folder.image_file_path.unlink(missing_ok=True)
        # It only contains what is different from the previous image
        build_folder.disk_file_path.unlink(missing_ok=True)

        # The image only gets its name once it's complete
        part_file_path = build_folder.image_file_path.with_suffix(".img.part")
        _create_sparse_file(part_file_path, IMAGE_SIZE)
        partitions = create_partitions(part_file_path)
        if machine_type.firmware_file_names:
            add_mbr(part_file_path, partitions[0])
        for partition in partitions:
            _create_sparse_file(partitions_folder_path / partition.name, partition.size)

        shutil.copy(rootfs_folder_path / machine_type.u_boot_path, build_folder.u_boot_file_path)
        write_device_tree(machine_type, build_folder)
        _fill_efi_partition(machine_type, build_folder, rootfs_folder_path)
        for slot in SLOTS:
            _fill_boot_partition(machine_type, build_folder, slot, rootfs_folder_path)
            _fill_system_partition(build_folder, slot, rootfs_folder_path)
        _fill_settings_partition(build_folder, settings_file_path)
        _fill_data_partition(build_folder)

        for partition in partitions:
            copy_partition(partitions_folder_path / partition.name, part_file_path, partition)
        part_file_path.rename(build_folder.image_file_path)
        shutil.rmtree(partitions_folder_path)
        log(f"The image is ready: {build_folder.image_file_path}")


def _create_sparse_file(file_path: Path, size: int) -> None:
    file_path.unlink(missing_ok=True)
    file_path.touch()
    os.truncate(file_path, size)


def _fill_efi_partition(machine_type: MachineType, build_folder: BuildFolder, rootfs_folder_path: Path) -> None:
    """Contains EFI Boot Guard, where U-Boot looks for it, and U-Boot itself when a firmware starts it."""
    create_fat(
        build_folder.partitions_folder_path / "efi",
        label="EFI",
        files={
            "EFI/BOOT/BOOTAA64.EFI": rootfs_folder_path / EFIBOOTGUARD_PATH,
            **firmware_files(machine_type, build_folder),
        },
    )


def _fill_boot_partition(
    machine_type: MachineType, build_folder: BuildFolder, slot: Slot, rootfs_folder_path: Path
) -> None:
    """Contains what EFI Boot Guard needs to boot the slot."""
    slot_config_folder_path = build_folder.partitions_folder_path / f"{slot.boot_partition_name}-content"
    write_slot_config(machine_type, slot, rootfs_folder_path, slot_config_folder_path)
    create_fat(
        build_folder.partitions_folder_path / slot.boot_partition_name,
        label=slot.boot_label,
        files={
            "EFILABEL": slot_config_folder_path / "EFILABEL",
            "BGENV.DAT": slot_config_folder_path / "BGENV.DAT",
            "Image": build_folder.kernel_file_path,
            "initramfs.img": build_folder.initramfs_file_path,
        },
    )


def _fill_system_partition(build_folder: BuildFolder, slot: Slot, rootfs_folder_path: Path) -> None:
    create_ext4(
        build_folder.partitions_folder_path / slot.system_partition_name,
        label=slot.system_partition_name,
        content_folder_path=rootfs_folder_path,
    )


def _fill_settings_partition(build_folder: BuildFolder, settings_file_path: Path) -> None:
    create_fat(
        build_folder.partitions_folder_path / SETTINGS_PARTITION_NAME,
        label=SETTINGS_PARTITION_NAME.upper(),
        files={SETTINGS_FILE_NAME: settings_file_path} if settings_file_path.exists() else {},
    )


def _fill_data_partition(build_folder: BuildFolder) -> None:
    content_folder_path = build_folder.partitions_folder_path / "data-content"
    content_folder_path.mkdir()
    for name in DATA_FOLDER_NAMES:
        (content_folder_path / name).mkdir()

    create_ext4(
        build_folder.partitions_folder_path / "data",
        "data",
        content_folder_path,
        # 4K blocks, even if it's small: it will be expanded on the first boot
        *("-b", "4096"),
    )
