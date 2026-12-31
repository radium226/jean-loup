import os
import shutil
import sys
from pathlib import Path

from radium226.jean_loup.system_builder.arch_linux import (
    Pacman,
    Repository,
    api_filesystems,
    create_root_folders,
    host_dns,
)
from radium226.jean_loup.system_builder.build_folder import BuildFolder, Step
from radium226.jean_loup.system_builder.download_cache import DownloadCache
from radium226.jean_loup.system_builder.locks import exclusive_lock, shared_lock
from radium226.jean_loup.system_builder.shell import log, run

PACKAGE_NAMES = Path(__file__).with_name("packages.txt").read_text().split()

# How pyinfra finds the customization
CUSTOMIZATION_FUNCTION = "radium226.jean_loup.system_builder.customization:customize_system"


def build_rootfs(build_folder: BuildFolder, download_cache: DownloadCache, repository: Repository) -> None:
    """Build the root filesystem. It has to run in a namespace, because its files belong to several users."""
    with (
        shared_lock(build_folder.lock_file_path(Step.EFIBOOTGUARD)),
        exclusive_lock(build_folder.lock_file_path(Step.ROOTFS)),
    ):
        log("Building the root filesystem...")
        rootfs_folder_path = build_folder.rootfs_folder_path
        build_folder.rootfs_ready_file_path.unlink(missing_ok=True)
        run("rm", "-rf", "--one-file-system", rootfs_folder_path)
        rootfs_folder_path.mkdir()

        create_root_folders(rootfs_folder_path)
        pacman = Pacman(build_folder.pacman_folder_path, download_cache, repository)
        pacman.install(rootfs_folder_path, PACKAGE_NAMES)
        _customize(rootfs_folder_path, build_folder.bg_setenv_file_path)
        _move_kernel(rootfs_folder_path, build_folder)
        _mark_as_updated(rootfs_folder_path)

        build_folder.mark_as_ready(build_folder.rootfs_ready_file_path)


def _customize(rootfs_folder_path: Path, bg_setenv_file_path: Path) -> None:
    log("Customizing the root filesystem...")
    with api_filesystems(rootfs_folder_path), host_dns(rootfs_folder_path):
        run(
            *(sys.executable, "-m", "pyinfra", "--yes"),
            *("--data", f"bg_setenv_file_path={bg_setenv_file_path}"),
            f"@chroot/{rootfs_folder_path}",
            CUSTOMIZATION_FUNCTION,
        )

    # Not in the customization, because the one of the host was mounted there
    resolv_conf_file_path = rootfs_folder_path / "etc/resolv.conf"
    resolv_conf_file_path.unlink()
    resolv_conf_file_path.symlink_to("../run/systemd/resolve/stub-resolv.conf")


def _move_kernel(rootfs_folder_path: Path, build_folder: BuildFolder) -> None:
    """Take the kernel and its initramfs out of the root filesystem: they are on the config partitions."""
    boot_folder_path = rootfs_folder_path / "boot"
    build_folder.kernel_file_path.parent.mkdir(exist_ok=True)
    shutil.copy(boot_folder_path / "Image", build_folder.kernel_file_path)
    shutil.copy(boot_folder_path / "initramfs-linux.img", build_folder.initramfs_file_path)
    run("find", boot_folder_path, "-mindepth", "1", "-delete")


def _mark_as_updated(rootfs_folder_path: Path) -> None:
    """Otherwise, systemd thinks at each boot that /usr has just been updated."""
    usr_folder_path = rootfs_folder_path / "usr"
    usr_folder_path.touch()
    updated_at = usr_folder_path.stat().st_mtime_ns
    for updated_file_path in (rootfs_folder_path / "etc/.updated", rootfs_folder_path / "var/.updated"):
        updated_file_path.touch()
        os.utime(updated_file_path, ns=(updated_at, updated_at))
