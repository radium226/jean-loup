"""The library used by EFI Boot Guard. The package of Arch Linux is only for x86, so it has to be compiled too."""

from pathlib import Path

from radium226.jean_loup.system_builder.bootloaders.cross_compilation import CROSS_COMPILE, make
from radium226.jean_loup.system_builder.download_cache import DownloadCache, SourceArchive

VERSION = "4.0.4"
SOURCE = SourceArchive(
    name="gnu-efi",
    url=f"https://github.com/ncroxon/gnu-efi/archive/refs/tags/{VERSION}.tar.gz",
    sha256="40b61e842a4efcbf80f3e53b2f220c044e8cfe46eb4dd6396c83b751240b1c0d",
)

MAKE_VARIABLES = ("ARCH=aarch64", f"CROSS_COMPILE={CROSS_COMPILE}")


def install_gnu_efi(download_cache: DownloadCache, source_folder_path: Path, sysroot_folder_path: Path) -> None:
    """Install the library and its headers in a folder, which looks like the root of an ARM system."""
    download_cache.extract_source(SOURCE, source_folder_path)
    make(*MAKE_VARIABLES, "lib", "inc", "gnuefi", folder_path=source_folder_path)
    make(
        *MAKE_VARIABLES,
        "SUBDIRS=lib inc gnuefi",  # Without the examples, which have not been compiled
        "PREFIX=/usr",
        f"INSTALLROOT={sysroot_folder_path}",
        "install",
        folder_path=source_folder_path,
    )
