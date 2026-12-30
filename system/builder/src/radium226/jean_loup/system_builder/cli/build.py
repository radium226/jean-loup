from collections.abc import Callable
from functools import wraps
from pathlib import Path

from click import BOOL, group, option, pass_obj
from click import Path as PathType

from radium226.jean_loup.system_builder.bootloaders import build_efibootguard, build_u_boot
from radium226.jean_loup.system_builder.build_folder import BuildFolder, Step
from radium226.jean_loup.system_builder.download_cache import DownloadCache


@group()
def build() -> None:
    """Build a part of the system. mise knows in which order, and what has changed."""


def with_download_cache(step: Step) -> Callable:
    """Add the options of the cache to a command, which is then called with the DownloadCache."""

    def decorate(function: Callable[[BuildFolder, DownloadCache], None]) -> Callable:
        @option(
            "--cache",
            "use_cache",
            type=BOOL,
            default=True,
            show_default=True,
            help="Use the cache of downloads, or download everything again.",
        )
        @option(
            "--cache-folder",
            "cache_folder_path",
            type=PathType(path_type=Path, file_okay=False, resolve_path=True),
            envvar="CACHE_FOLDER_PATH",
            default="../.cache",
            show_default=True,
            show_envvar=True,
            help="Where the downloads are kept.",
        )
        @pass_obj
        @wraps(function)
        def call(build_folder: BuildFolder, cache_folder_path: Path, *, use_cache: bool) -> None:
            if use_cache:
                download_cache = DownloadCache(cache_folder_path)
            else:
                download_cache = DownloadCache.create_empty(build_folder.empty_cache_folder_path(step))
            function(build_folder, download_cache)

        return call

    return decorate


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
