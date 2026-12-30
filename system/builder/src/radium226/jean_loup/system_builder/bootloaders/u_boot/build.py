import shutil
from pathlib import Path

from radium226.jean_loup.system_builder.bootloaders.cross_compilation import CROSS_COMPILE, make
from radium226.jean_loup.system_builder.build_folder import BuildFolder, Step
from radium226.jean_loup.system_builder.download_cache import DownloadCache, SourceArchive
from radium226.jean_loup.system_builder.locks import exclusive_lock
from radium226.jean_loup.system_builder.shell import BuildError, log, run

VERSION = "2026.10"
SOURCE = SourceArchive(
    name="u-boot",
    url=f"https://github.com/u-boot/u-boot/archive/refs/tags/v{VERSION}.tar.gz",
    sha256="f943a88389c8fd70a6b0d061a88267465e143c7ca6ea2b75837ab20f5b60c739",
)

# What is different from the default configuration
CONFIG_FILE_PATH = Path(__file__).with_name("u-boot.config")

# U-Boot silently drops the options whose dependencies are missing. Without these ones, there is no watchdog.
REQUIRED_OPTIONS = ("CONFIG_WDT_SBSA=y", "CONFIG_WATCHDOG_AUTOSTART=y")

MAKE_ENV = {
    "CROSS_COMPILE": CROSS_COMPILE,
    # Its Python modules are the ones of the host, and not of the virtual environment of the builder
    "PYTHON3": "/usr/bin/python3",
}


def build_u_boot(build_folder: BuildFolder, download_cache: DownloadCache) -> None:
    with exclusive_lock(build_folder.lock_file_path(Step.U_BOOT)):
        log("Building U-Boot...")
        shutil.rmtree(build_folder.u_boot_folder_path, ignore_errors=True)
        source_folder_path = build_folder.u_boot_folder_path / "source"
        download_cache.extract_source(SOURCE, source_folder_path)

        _configure(source_folder_path)
        make("u-boot.bin", folder_path=source_folder_path, env=MAKE_ENV)

        build_folder.u_boot_file_path.parent.mkdir()
        shutil.copy(source_folder_path / "u-boot.bin", build_folder.u_boot_file_path)


def _configure(source_folder_path: Path) -> None:
    make("qemu_arm64_defconfig", folder_path=source_folder_path, env=MAKE_ENV)
    run("./scripts/kconfig/merge_config.sh", "-m", ".config", CONFIG_FILE_PATH, cwd=source_folder_path, env=MAKE_ENV)
    make("olddefconfig", folder_path=source_folder_path, env=MAKE_ENV)

    options = (source_folder_path / ".config").read_text().splitlines()
    for required_option in REQUIRED_OPTIONS:
        if required_option not in options:
            raise BuildError(f"U-Boot has dropped {required_option}!")
