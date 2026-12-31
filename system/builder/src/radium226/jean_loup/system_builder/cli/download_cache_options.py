from collections.abc import Callable
from functools import wraps
from pathlib import Path

from click import BOOL, option, pass_obj
from click import Path as PathType

from radium226.jean_loup.system_builder.build_folder import BuildFolder, Step
from radium226.jean_loup.system_builder.download_cache import DownloadCache


def with_download_cache(step: Step, *, for_each: str | None = None) -> Callable:
    """Add the options of the cache to a command, which is then called with the BuildFolder and the DownloadCache.

    When a step can run several times at once, `for_each` is the name of the folder which is different each time.
    """

    def decorate(function: Callable) -> Callable:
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
        def call(
            build_folder: BuildFolder, /, *args: object, cache_folder_path: Path, use_cache: bool, **options: object
        ) -> None:
            if use_cache:
                download_cache = DownloadCache(cache_folder_path)
            else:
                name = f"{step}-{Path(str(options[for_each])).name}" if for_each else step
                download_cache = DownloadCache.create_empty(build_folder.empty_cache_folder_path(name))
            function(build_folder, download_cache, *args, **options)

        return call

    return decorate
