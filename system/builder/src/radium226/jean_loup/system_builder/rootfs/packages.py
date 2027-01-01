"""The first layer: the packages of Arch Linux ARM, our own ones, and what the application needs."""

from collections.abc import Sequence
from pathlib import Path

from radium226.jean_loup.system_builder.arch_linux import Pacman, Repository, create_root_folders
from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.download_cache import DownloadCache
from radium226.jean_loup.system_builder.machine_types import MachineType
from radium226.jean_loup.system_builder.rootfs.layers import Layer, new_layer
from radium226.jean_loup.system_builder.rootfs.no_extract import NO_EXTRACT_OPTION
from radium226.jean_loup.system_builder.shell import log

PACKAGE_NAMES = Path(__file__).with_name("packages.txt").read_text().split()


def install_packages(
    machine_type: MachineType,
    build_folder: BuildFolder,
    download_cache: DownloadCache,
    repository: Repository,
    app_dependency_names: Sequence[str],
) -> None:
    with new_layer(build_folder, Layer.PACKAGES) as rootfs_folder_path:
        log("Installing the packages...")
        create_root_folders(rootfs_folder_path)
        pacman = Pacman(build_folder.pacman_folder_path, download_cache, repository, NO_EXTRACT_OPTION)
        machine_package_names = [machine_type.kernel_package_name, *machine_type.other_package_names]
        pacman.install(rootfs_folder_path, [*PACKAGE_NAMES, *machine_package_names, *app_dependency_names])
