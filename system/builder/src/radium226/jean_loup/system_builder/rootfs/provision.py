"""The second layer: what pyinfra configures, and the initramfs."""

import shutil
import sys
from pathlib import Path

from radium226.jean_loup.system_builder.arch_linux import api_filesystems, host_dns
from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.rootfs.layers import Layer, new_layer
from radium226.jean_loup.system_builder.shell import log, run

# How pyinfra finds what to do
PROVISION_FUNCTION = "radium226.jean_loup.system_builder.provision:provision_system"


def provision_rootfs(build_folder: BuildFolder) -> None:
    with new_layer(build_folder, Layer.PROVISION) as rootfs_folder_path:
        log("Provisioning the root filesystem...")
        _run_pyinfra(rootfs_folder_path)
        _link_resolv_conf(rootfs_folder_path)
        _move_kernel(rootfs_folder_path, build_folder)


def _run_pyinfra(rootfs_folder_path: Path) -> None:
    with api_filesystems(rootfs_folder_path), host_dns(rootfs_folder_path):
        run(
            *(sys.executable, "-m", "pyinfra", "--yes"),
            f"@chroot/{rootfs_folder_path}",
            PROVISION_FUNCTION,
        )


def _link_resolv_conf(rootfs_folder_path: Path) -> None:
    """Use systemd-resolved. pyinfra can't do it, because the file of the host is mounted there."""
    resolv_conf_file_path = rootfs_folder_path / "etc/resolv.conf"
    resolv_conf_file_path.unlink()
    resolv_conf_file_path.symlink_to("../run/systemd/resolve/stub-resolv.conf")


def _move_kernel(rootfs_folder_path: Path, build_folder: BuildFolder) -> None:
    """Take the kernel and its initramfs out of the root filesystem: they are on the boot partitions."""
    boot_folder_path = rootfs_folder_path / "boot"
    build_folder.kernel_file_path.parent.mkdir(exist_ok=True)
    shutil.copy(boot_folder_path / "Image", build_folder.kernel_file_path)
    shutil.copy(boot_folder_path / "initramfs-linux.img", build_folder.initramfs_file_path)
    run("find", boot_folder_path, "-mindepth", "1", "-delete")
