"""The last layer: the application, which changes much more often than the system."""

import os
from pathlib import Path

from radium226.jean_loup.system_builder.arch_linux import Pacman, Repository
from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.download_cache import DownloadCache
from radium226.jean_loup.system_builder.rootfs.layers import Layer, new_layer
from radium226.jean_loup.system_builder.rootfs.no_extract import NO_EXTRACT_OPTION
from radium226.jean_loup.system_builder.shell import capture, log

APP_PACKAGE_NAME = "jean-loup"


def install_app(build_folder: BuildFolder, download_cache: DownloadCache, repository: Repository) -> None:
    """Install the package of the application. Its dependencies are already in the first layer."""
    with new_layer(build_folder, Layer.APP) as rootfs_folder_path:
        log("Installing the application...")
        pacman = Pacman(build_folder.pacman_folder_path, download_cache, repository, NO_EXTRACT_OPTION)
        pacman.install_our_package(rootfs_folder_path, APP_PACKAGE_NAME)
        _mark_as_updated(rootfs_folder_path)


def read_dependency_names(pkgbuild_file_path: Path) -> list[str]:
    """Return what a PKGBUILD depends on. Its package is not needed, so the first layer doesn't change with it."""
    return capture("bash", "-c", 'source "${1}" && echo "${depends[@]}"', "bash", pkgbuild_file_path).split()


def _mark_as_updated(rootfs_folder_path: Path) -> None:
    """Otherwise, systemd thinks at each boot that /usr has just been updated."""
    usr_folder_path = rootfs_folder_path / "usr"
    usr_folder_path.touch()
    updated_at = usr_folder_path.stat().st_mtime_ns
    for updated_file_path in (rootfs_folder_path / "etc/.updated", rootfs_folder_path / "var/.updated"):
        updated_file_path.touch()
        os.utime(updated_file_path, ns=(updated_at, updated_at))
