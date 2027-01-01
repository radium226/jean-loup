from pathlib import Path

from click import Path as PathType
from click import group, option, pass_obj

from radium226.jean_loup.system_builder import rootfs
from radium226.jean_loup.system_builder.arch_linux import Repository
from radium226.jean_loup.system_builder.build_folder import BuildFolder, Step
from radium226.jean_loup.system_builder.download_cache import DownloadCache
from radium226.jean_loup.system_builder.machine_types import MachineType
from radium226.jean_loup.system_builder.namespace import enter_namespace

from .download_cache_options import with_download_cache
from .machine_option import with_machine_type

with_repository = option(
    "--repository-folder",
    "repository_folder_path",
    type=PathType(path_type=Path, file_okay=False, resolve_path=True),
    default="../packages/build/repository",
    show_default=True,
    help="Where our own packages are.",
)


@group("prepare-rootfs")
def prepare_rootfs() -> None:
    """Build a layer of the root filesystem. mise knows in which order, and what has changed."""


@prepare_rootfs.command("install-packages")
@with_machine_type
@with_repository
@option(
    "--app-pkgbuild",
    "app_pkgbuild_file_path",
    type=PathType(path_type=Path, exists=True, dir_okay=False, resolve_path=True),
    default="../packages/jean-loup/PKGBUILD",
    show_default=True,
    help="Where the dependencies of the application are.",
)
@with_download_cache(Step.INSTALL_PACKAGES)
def install_packages(
    build_folder: BuildFolder,
    download_cache: DownloadCache,
    machine_type: MachineType,
    repository_folder_path: Path,
    app_pkgbuild_file_path: Path,
) -> None:
    """Install the packages of the system, and the dependencies of the application."""
    enter_namespace()
    app_dependency_names = rootfs.read_dependency_names(app_pkgbuild_file_path)
    rootfs.install_packages(
        machine_type,
        build_folder.of_machine(machine_type),
        download_cache,
        Repository(repository_folder_path),
        app_dependency_names,
    )


@prepare_rootfs.command("provision")
@with_machine_type
@pass_obj
def provision(build_folder: BuildFolder, machine_type: MachineType) -> None:
    """Configure the system with pyinfra."""
    enter_namespace()
    rootfs.provision_rootfs(machine_type, build_folder.of_machine(machine_type))


@prepare_rootfs.command("install-app")
@with_machine_type
@with_repository
@with_download_cache(Step.INSTALL_APP)
def install_app(
    build_folder: BuildFolder,
    download_cache: DownloadCache,
    machine_type: MachineType,
    repository_folder_path: Path,
) -> None:
    """Install the package of the application."""
    enter_namespace()
    rootfs.install_app(build_folder.of_machine(machine_type), download_cache, Repository(repository_folder_path))
