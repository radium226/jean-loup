import os
import shutil
from pathlib import Path

from radium226.jean_loup.system_builder.arch_linux import Pacman, api_filesystems, host_dns
from radium226.jean_loup.system_builder.build_folder import BuildFolder, Step
from radium226.jean_loup.system_builder.download_cache import DownloadCache
from radium226.jean_loup.system_builder.locks import exclusive_lock, shared_lock
from radium226.jean_loup.system_builder.packages.chroot import (
    HOME_FOLDER_PATH,
    USER_ID,
    capture_as_builder,
    run_as_builder,
)
from radium226.jean_loup.system_builder.packages.distcc import can_use_distcc, distcc_server
from radium226.jean_loup.system_builder.packages.recipe import Recipe, parse_recipe
from radium226.jean_loup.system_builder.shell import BuildError, log, run

# In the chroot
RECIPE_FOLDER_PATH = HOME_FOLDER_PATH / "recipe"
OUTPUT_FOLDER_PATH = HOME_FOLDER_PATH / "output"
MAKEPKG_CONFIG_FILE_PATH = Path("/etc/makepkg.conf.d/jean-loup.conf")


def build_package(recipe_folder_path: Path, build_folder: BuildFolder, pacman: Pacman, *, use_distcc: bool) -> None:
    """Build the package of a PKGBUILD, and add it to the repository."""
    if not (recipe_folder_path / "PKGBUILD").exists():
        raise BuildError(f"There is no PKGBUILD in {recipe_folder_path}!")

    package_name = recipe_folder_path.name
    with (
        shared_lock(build_folder.lock_file_path(Step.PACKAGE_CHROOT)),
        exclusive_lock(build_folder.lock_file_path(package_name)),
    ):
        log(f"Building {package_name}...")
        ready_file_path = build_folder.package_ready_file_path(package_name)
        ready_file_path.unlink(missing_ok=True)
        work_folder_path = build_folder.package_work_folder_path(package_name)
        run("rm", "-rf", "--one-file-system", work_folder_path)
        work_folder_path.mkdir(parents=True)

        # A clean copy, so that the package can't depend on what another one has installed
        chroot_folder_path = work_folder_path / "chroot"
        run("cp", "--archive", "--reflink=auto", build_folder.package_chroot_folder_path, chroot_folder_path)
        recipe = _read_recipe(chroot_folder_path, recipe_folder_path)
        pacman.install(chroot_folder_path, recipe.dependency_names)
        _fetch_sources(chroot_folder_path, recipe, pacman.download_cache)

        if use_distcc and can_use_distcc(chroot_folder_path):
            with distcc_server(work_folder_path) as distcc_address:
                _run_makepkg(chroot_folder_path, distcc_address)
        else:
            _run_makepkg(chroot_folder_path)

        pacman.repository.add(list(_inside(chroot_folder_path, OUTPUT_FOLDER_PATH).iterdir()))
        build_folder.mark_as_ready(ready_file_path)
        run("rm", "-rf", "--one-file-system", work_folder_path)


def _read_recipe(chroot_folder_path: Path, recipe_folder_path: Path) -> Recipe:
    """Copy the PKGBUILD to the chroot, and ask makepkg what it contains."""
    shutil.copytree(recipe_folder_path, _inside(chroot_folder_path, RECIPE_FOLDER_PATH))
    _give_to_builder(chroot_folder_path, RECIPE_FOLDER_PATH)
    with api_filesystems(chroot_folder_path):
        return parse_recipe(capture_as_builder(chroot_folder_path, RECIPE_FOLDER_PATH, "makepkg", "--printsrcinfo"))


def _fetch_sources(chroot_folder_path: Path, recipe: Recipe, download_cache: DownloadCache) -> None:
    """Put the sources next to the PKGBUILD, where makepkg looks for them before downloading them."""
    for source in recipe.sources:
        archive_file_path = download_cache.fetch_source(source.archive)
        shutil.copy(archive_file_path, _inside(chroot_folder_path, RECIPE_FOLDER_PATH / source.file_name))
    _give_to_builder(chroot_folder_path, RECIPE_FOLDER_PATH)


def _run_makepkg(chroot_folder_path: Path, distcc_address: str | None = None) -> None:
    job_count = os.process_cpu_count()
    _inside(chroot_folder_path, OUTPUT_FOLDER_PATH).mkdir()
    _give_to_builder(chroot_folder_path, OUTPUT_FOLDER_PATH)
    _inside(chroot_folder_path, MAKEPKG_CONFIG_FILE_PATH).write_text(
        f"BUILDENV=({'distcc' if distcc_address else '!distcc'} color !ccache check !sign)\n"
        f"MAKEFLAGS='--jobs={job_count}'\n"
        f"PKGDEST='{OUTPUT_FOLDER_PATH}'\n"
        "PACKAGER='Jean-Loup <jean-loup@localhost>'\n"
    )
    env = {"DISTCC_HOSTS": f"{distcc_address}/{job_count}"} if distcc_address else {}
    with api_filesystems(chroot_folder_path), host_dns(chroot_folder_path):
        run_as_builder(chroot_folder_path, RECIPE_FOLDER_PATH, "makepkg", **env)


def _give_to_builder(chroot_folder_path: Path, folder_path: Path) -> None:
    run("chown", "--recursive", f"{USER_ID}:{USER_ID}", _inside(chroot_folder_path, folder_path))


def _inside(chroot_folder_path: Path, path: Path) -> Path:
    """Return where a path of the chroot is on the host."""
    return chroot_folder_path / path.relative_to("/")
