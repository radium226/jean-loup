from pathlib import Path

from click import BOOL, argument, command, option
from click import Path as PathType

from radium226.jean_loup.system_builder.arch_linux import Pacman, Repository
from radium226.jean_loup.system_builder.build_folder import BuildFolder, Step
from radium226.jean_loup.system_builder.download_cache import DownloadCache
from radium226.jean_loup.system_builder.namespace import enter_namespace
from radium226.jean_loup.system_builder.packages import build_package as build_package_of_recipe
from radium226.jean_loup.system_builder.packages import build_package_chroot as build_chroot

from .download_cache_options import with_download_cache


@command("build-package-chroot")
@with_download_cache(Step.PACKAGE_CHROOT)
def build_package_chroot(build_folder: BuildFolder, download_cache: DownloadCache) -> None:
    """Install the ARM system where the packages are built."""
    enter_namespace()
    build_chroot(build_folder, _create_pacman(build_folder, download_cache))


@command("build-package")
@argument(
    "recipe_folder_path",
    metavar="FOLDER",
    type=PathType(path_type=Path, exists=True, file_okay=False, resolve_path=True),
)
@option(
    "--source-file",
    "source_file_paths",
    type=PathType(path_type=Path, exists=True, dir_okay=False, resolve_path=True),
    multiple=True,
    help="A source of the PKGBUILD which is not in FOLDER. It can be given several times.",
)
@option(
    "--distcc",
    "use_distcc",
    type=BOOL,
    default=True,
    show_default=True,
    help="Compile with the cross-compiler of the host when it's possible, or only with the emulation.",
)
@with_download_cache(Step.PACKAGE, for_each="recipe_folder_path")
def build_package(
    build_folder: BuildFolder,
    download_cache: DownloadCache,
    recipe_folder_path: Path,
    source_file_paths: tuple[Path, ...],
    *,
    use_distcc: bool,
) -> None:
    """Build the package whose PKGBUILD is in FOLDER."""
    enter_namespace()
    pacman = _create_pacman(build_folder, download_cache)
    build_package_of_recipe(
        recipe_folder_path, build_folder, pacman, source_file_paths=source_file_paths, use_distcc=use_distcc
    )


def _create_pacman(build_folder: BuildFolder, download_cache: DownloadCache) -> Pacman:
    return Pacman(build_folder.pacman_folder_path, download_cache, Repository(build_folder.repository_folder_path))
