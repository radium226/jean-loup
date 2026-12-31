from pathlib import Path

from click import BOOL, argument, group, option, pass_obj
from click import Path as PathType

from radium226.jean_loup.system_builder.arch_linux import Pacman, Repository
from radium226.jean_loup.system_builder.bootloaders import build_efibootguard, build_u_boot
from radium226.jean_loup.system_builder.build_folder import BuildFolder, Step
from radium226.jean_loup.system_builder.download_cache import DownloadCache
from radium226.jean_loup.system_builder.image import build_image
from radium226.jean_loup.system_builder.namespace import enter_namespace
from radium226.jean_loup.system_builder.packages import build_package, build_package_chroot
from radium226.jean_loup.system_builder.rootfs import build_rootfs

from .download_cache_options import with_download_cache


@group()
def build() -> None:
    """Build a part of the system. mise knows in which order, and what has changed."""


@build.command("u-boot")
@with_download_cache(Step.U_BOOT)
def u_boot(build_folder: BuildFolder, download_cache: DownloadCache) -> None:
    """Cross-compile U-Boot."""
    build_u_boot(build_folder, download_cache)


@build.command("efibootguard")
@with_download_cache(Step.EFIBOOTGUARD)
def efibootguard(build_folder: BuildFolder, download_cache: DownloadCache) -> None:
    """Cross-compile EFI Boot Guard, and configure the slots."""
    build_efibootguard(build_folder, download_cache)


@build.command("package-chroot")
@with_download_cache(Step.PACKAGE_CHROOT)
def package_chroot(build_folder: BuildFolder, download_cache: DownloadCache) -> None:
    """Install the ARM system where the packages are built."""
    enter_namespace()
    build_package_chroot(build_folder, _pacman_for_packages(build_folder, download_cache))


@build.command("package")
@argument(
    "recipe_folder_path",
    metavar="FOLDER",
    type=PathType(path_type=Path, exists=True, file_okay=False, resolve_path=True),
)
@option(
    "--distcc",
    "use_distcc",
    type=BOOL,
    default=True,
    show_default=True,
    help="Compile with the cross-compiler of the host when it's possible, or only with the emulation.",
)
@with_download_cache("package")
def package(
    build_folder: BuildFolder, download_cache: DownloadCache, recipe_folder_path: Path, *, use_distcc: bool
) -> None:
    """Build the package whose PKGBUILD is in FOLDER."""
    enter_namespace()
    pacman = _pacman_for_packages(build_folder, download_cache)
    build_package(recipe_folder_path, build_folder, pacman, use_distcc=use_distcc)


def _pacman_for_packages(build_folder: BuildFolder, download_cache: DownloadCache) -> Pacman:
    return Pacman(build_folder.pacman_folder_path, download_cache, Repository(build_folder.repository_folder_path))


@build.command("rootfs")
@option(
    "--repository-folder",
    "repository_folder_path",
    type=PathType(path_type=Path, file_okay=False, resolve_path=True),
    default="../packages/build/repository",
    show_default=True,
    help="Where our own packages are.",
)
@with_download_cache(Step.ROOTFS)
def rootfs(build_folder: BuildFolder, download_cache: DownloadCache, repository_folder_path: Path) -> None:
    """Install the packages and customize the system."""
    enter_namespace()
    build_rootfs(build_folder, download_cache, Repository(repository_folder_path))


@build.command("image")
@pass_obj
def image(build_folder: BuildFolder) -> None:
    """Assemble the disk image."""
    enter_namespace()
    build_image(build_folder)
